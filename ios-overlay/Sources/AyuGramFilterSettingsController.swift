import Foundation
import UIKit
import CryptoKit
import UniformTypeIdentifiers
import ObjectiveC
import CommonCrypto
import Display
import SwiftSignalKit
import TelegramCore
import TextFormat
import Postbox
import TelegramPresentationData
import ItemListUI
import AccountContext
import EmojiTextAttachmentView
import SettingsModel
import PeerSelectionController

private let ayuGramTelegramSourceSHA = "AYUGRAM_TELEGRAM_SHA_PLACEHOLDER"
private let ayuGramAndroidSourceSHA = "AYUGRAM_ANDROID_SHA_PLACEHOLDER"

private struct AyuGramReadStateTransferRecord: Codable {
    let peerId: PeerId
    let namespace: Int32
    let maxIncomingReadId: Int32
    let maxKnownId: Int32
    let unreadCount: Int32
}

private struct AyuGramTextRevisionTransferRecord: Codable {
    let timestamp: Int32
    let savedAt: Int64
    let text: String
    let entities: [MessageTextEntity]?
}

private struct AyuGramMessageHistoryTransferRecord: Codable {
    let messageId: String
    let revisions: [AyuGramTextRevisionTransferRecord]
}

private struct AyuGramDeletedHistoryTransferRecord: Codable {
    let messageId: String
    let peerTitle: String
    let authorTitle: String?
    let timestamp: Int32
    let savedAt: Int64
    let text: String
    let entities: [MessageTextEntity]?
    let reactions: [MessageReaction]?
    let groupingId: Int64?
}

private struct AyuGramReadStateTransferSnapshot: Codable {
    let version: Int
    let accountPeerId: PeerId
    let createdAt: Int64
    let records: [AyuGramReadStateTransferRecord]
    let messageHistory: [AyuGramMessageHistoryTransferRecord]?
    let deletedHistory: [AyuGramDeletedHistoryTransferRecord]?
}

private struct AyuGramReadStateTransferEnvelope: Codable {
    let version: Int
    let salt: Data
    let sealed: Data
}

private func ayuGramReadStateTransferKey(passphrase: String, salt: Data) throws -> SymmetricKey {
    let password = Data(passphrase.utf8)
    var key = Data(count: 32)
    let status = password.withUnsafeBytes { passwordBytes in
        salt.withUnsafeBytes { saltBytes in
            key.withUnsafeMutableBytes { keyBytes in
                CCKeyDerivationPBKDF(CCPBKDFAlgorithm(kCCPBKDF2), passwordBytes.baseAddress!.assumingMemoryBound(to: Int8.self), password.count,
                                    saltBytes.baseAddress!.assumingMemoryBound(to: UInt8.self), salt.count,
                                    CCPseudoRandomAlgorithm(kCCPRFHmacAlgSHA256), 600_000,
                                    keyBytes.baseAddress!.assumingMemoryBound(to: UInt8.self), key.count)
            }
        }
    }
    guard status == kCCSuccess else {
        throw NSError(domain: "AyuGramReadStateTransfer", code: 5)
    }
    return SymmetricKey(data: key)
}

private func ayuGramSealReadStateTransfer(_ snapshot: AyuGramReadStateTransferSnapshot, passphrase: String) throws -> Data {
    let salt = Data((0..<16).map { _ in UInt8.random(in: .min ... .max) })
    let key = try ayuGramReadStateTransferKey(passphrase: passphrase, salt: salt)
    let cleartext = try JSONEncoder().encode(snapshot)
    guard let sealed = try AES.GCM.seal(cleartext, using: key).combined else {
        throw NSError(domain: "AyuGramReadStateTransfer", code: 4)
    }
    return try JSONEncoder().encode(AyuGramReadStateTransferEnvelope(version: 2, salt: salt, sealed: sealed))
}

private func ayuGramOpenReadStateTransfer(_ data: Data, passphrase: String) throws -> AyuGramReadStateTransferSnapshot {
    guard data.count <= 64 * 1024 * 1024 else {
        throw NSError(domain: "AyuGramReadStateTransfer", code: 6)
    }
    let envelope = try JSONDecoder().decode(AyuGramReadStateTransferEnvelope.self, from: data)
    guard envelope.version == 1 || envelope.version == 2 else {
        throw NSError(domain: "AyuGramReadStateTransfer", code: 1)
    }
    let key = try ayuGramReadStateTransferKey(passphrase: passphrase, salt: envelope.salt)
    let box = try AES.GCM.SealedBox(combined: envelope.sealed)
    let cleartext = try AES.GCM.open(box, using: key)
    let snapshot = try JSONDecoder().decode(AyuGramReadStateTransferSnapshot.self, from: cleartext)
    guard snapshot.version == 1 || snapshot.version == 2 else {
        throw NSError(domain: "AyuGramReadStateTransfer", code: 2)
    }
    return snapshot
}

private func ayuGramReadStateTransferSnapshot(context: AccountContext) -> Signal<AyuGramReadStateTransferSnapshot, NoError> {
    return context.account.postbox.transaction { transaction -> AyuGramReadStateTransferSnapshot in
        var records: [AyuGramReadStateTransferRecord] = []
        for peerId in transaction.chatListGetAllPeerIds() {
            guard let states = transaction.getPeerReadStates(peerId) else {
                continue
            }
            for (namespace, state) in states where namespace == Namespaces.Message.Cloud {
                if case let .idBased(maxIncomingReadId, _, maxKnownId, unreadCount, _) = state {
                    records.append(AyuGramReadStateTransferRecord(peerId: peerId, namespace: namespace, maxIncomingReadId: maxIncomingReadId, maxKnownId: maxKnownId, unreadCount: unreadCount))
                }
            }
        }
        let historyNamespace = "ayugram.messageTextHistory.v1"
        var messageHistory: [AyuGramMessageHistoryTransferRecord] = []
        var historyBytes = 0
        for (key, value) in transaction.getAllNoticeEntries() {
            let combinedKey = key.stringValue
            guard combinedKey.hasPrefix(historyNamespace) else {
                continue
            }
            let messageId = String(combinedKey.dropFirst(historyNamespace.count))
            guard !messageId.isEmpty,
                  let revisions = value.get([AyuGramTextRevisionTransferRecord].self) else {
                continue
            }
            let record = AyuGramMessageHistoryTransferRecord(messageId: messageId, revisions: Array(revisions.suffix(20)))
            let recordSize = (try? JSONEncoder().encode(record).count) ?? Int.max
            guard recordSize <= 512 * 1024, historyBytes + recordSize <= 32 * 1024 * 1024 else {
                continue
            }
            historyBytes += recordSize
            messageHistory.append(record)
        }
        let deletedKey = NoticeEntryKey(namespace: ValueBoxKey("ayugram.deletedText.v1"), key: ValueBoxKey("records"))
        let storedDeletedHistory = transaction.getNoticeEntry(key: deletedKey)?.get([AyuGramDeletedHistoryTransferRecord].self) ?? []
        var deletedHistory: [AyuGramDeletedHistoryTransferRecord] = []
        for record in storedDeletedHistory.suffix(100).reversed() {
            let recordSize = (try? JSONEncoder().encode(record).count) ?? Int.max
            guard recordSize <= 512 * 1024, historyBytes + recordSize <= 32 * 1024 * 1024 else {
                continue
            }
            historyBytes += recordSize
            deletedHistory.append(record)
        }
        deletedHistory.reverse()
        return AyuGramReadStateTransferSnapshot(version: 2, accountPeerId: context.account.peerId, createdAt: Int64(Date().timeIntervalSince1970), records: records, messageHistory: messageHistory, deletedHistory: deletedHistory)
    }
}

private func ayuGramApplyReadStateTransfer(_ snapshot: AyuGramReadStateTransferSnapshot, context: AccountContext) -> Signal<Int, NoError> {
    guard (snapshot.version == 1 || snapshot.version == 2), snapshot.accountPeerId == context.account.peerId else {
        return .single(-1)
    }
    return context.account.postbox.transaction { transaction -> Int in
        var updatedCount = 0
        for record in snapshot.records where record.namespace == Namespaces.Message.Cloud {
            guard let states = transaction.getPeerReadStates(record.peerId),
                  let matchingState = states.first(where: { $0.0 == record.namespace }) else {
                continue
            }
            guard case let .idBased(localIncomingReadId, localOutgoingReadId, localKnownId, localUnreadCount, _) = matchingState.1,
                  localUnreadCount > record.unreadCount else {
                continue
            }
            let updatedState = PeerReadState.idBased(
                maxIncomingReadId: max(localIncomingReadId, record.maxIncomingReadId),
                maxOutgoingReadId: localOutgoingReadId,
                maxKnownId: max(localKnownId, record.maxKnownId),
                count: record.unreadCount,
                markedUnread: false
            )
            transaction.resetIncomingReadStates([record.peerId: [record.namespace: updatedState]])
            updatedCount += 1
        }
        let cutoff = Int64(Date().timeIntervalSince1970) - 30 * 24 * 60 * 60
        for record in snapshot.messageHistory ?? [] {
            let key = NoticeEntryKey(namespace: ValueBoxKey("ayugram.messageTextHistory.v1"), key: ValueBoxKey(record.messageId))
            let local = transaction.getNoticeEntry(key: key)?.get([AyuGramTextRevisionTransferRecord].self) ?? []
            var merged = local.filter { $0.savedAt >= cutoff }
            for revision in record.revisions where revision.savedAt >= cutoff {
                if !merged.contains(where: { $0.savedAt == revision.savedAt && $0.text == revision.text }) {
                    merged.append(revision)
                }
            }
            merged.sort { $0.savedAt < $1.savedAt }
            let retained = Array(merged.suffix(20))
            if !retained.isEmpty {
                transaction.setNoticeEntry(key: key, value: CodableEntry(retained))
                updatedCount += 1
            }
        }
        let deletedKey = NoticeEntryKey(namespace: ValueBoxKey("ayugram.deletedText.v1"), key: ValueBoxKey("records"))
        var deleted = transaction.getNoticeEntry(key: deletedKey)?.get([AyuGramDeletedHistoryTransferRecord].self)?.filter { $0.savedAt >= cutoff } ?? []
        for record in snapshot.deletedHistory ?? [] where record.savedAt >= cutoff {
            if !deleted.contains(where: { $0.messageId == record.messageId }) {
                deleted.append(record)
            }
        }
        deleted.sort { $0.savedAt < $1.savedAt }
        let retainedDeleted = Array(deleted.suffix(100))
        if !retainedDeleted.isEmpty {
            transaction.setNoticeEntry(key: deletedKey, value: CodableEntry(retainedDeleted))
            updatedCount += retainedDeleted.count
        }
        return updatedCount
    }
}

private var ayuGramReadStateTransferPickerKey: UInt8 = 0

private final class AyuGramReadStateTransferPickerDelegate: NSObject, UIDocumentPickerDelegate {
    private let completion: (URL?) -> Void

    init(completion: @escaping (URL?) -> Void) {
        self.completion = completion
    }

    func documentPicker(_ controller: UIDocumentPickerViewController, didPickDocumentsAt urls: [URL]) {
        completion(urls.first)
    }

    func documentPickerWasCancelled(_ controller: UIDocumentPickerViewController) {
        completion(nil)
    }
}

private let ayuGramSettingsTranslations: [String: [String: String]] = [
    "Offline-after-online Ghost Mode flag": [
        "be": "Неадкладны пераход у рэжым афлайн пасля статусу анлайн",
        "es": "En línea y luego fuera de línea",
        "pt": "Imediato offline após online",
        "uk": "Офлайн одразу після онлайну"
    ],
    "Ghost Mode": [
        "be": "Рэжым Прывіду",
        "es": "Modo fantasma",
        "pt": "Modo fantasma",
        "uk": "Режим привида"
    ],
    "Automatically schedule messages": [
        "be": "Аўтаматычна адкладаць паведамленні",
        "es": "Programar mensajes automáticamente",
        "pt": "Agendar mensagens automaticamente",
        "uk": "Автоматично планувати повідомлення"
    ],
    "Case-insensitive matching": [
        "be": "Не ўлічваць рэгістр",
        "es": "Ignorar mayúsculas y minúsculas",
        "pt": "Ignorar maiúsculas e minúsculas",
        "uk": "Не враховувати регістр"
    ],
    "Filter messages in chats": [
        "be": "Фільтраваць паведамленні ў чатах",
        "es": "Filtrar mensajes en chats",
        "pt": "Filtrar mensagens nos chats",
        "uk": "Фільтрувати повідомлення в чатах"
    ],
    "Send read receipts": [
        "be": "Адпраўляць адзнакі прачытання",
        "es": "Enviar confirmaciones de lectura",
        "pt": "Enviar confirmações de leitura",
        "uk": "Надсилати сповіщення про прочитання"
    ],
    "Show online status": [
        "be": "Паказваць статус анлайн",
        "es": "Mostrar estado en línea",
        "pt": "Mostrar status online",
        "uk": "Показувати статус онлайн"
    ],
    "Send typing status": [
        "be": "Адпраўляць статус набору",
        "es": "Enviar estado de escritura",
        "pt": "Enviar status de digitação",
        "uk": "Надсилати статус набору тексту"
    ],
    "Hide sponsored messages in chats": [
        "be": "Хаваць спонсарскія паведамленні ў чатах",
        "es": "Ocultar mensajes patrocinados en chats",
        "pt": "Ocultar mensagens patrocinadas nos chats",
        "uk": "Приховувати спонсорські повідомлення в чатах"
    ],
    "Media in private chats": [
        "be": "Медыя з прыватных чатаў",
        "es": "Contenido multimedia de chats privados",
        "pt": "Mídia de conversas privadas",
        "uk": "Медіа з приватних чатів"
    ],
    "Media in public channels": [
        "be": "Медыя з публічных каналаў",
        "es": "Contenido multimedia de canales públicos",
        "pt": "Mídia de canais públicos",
        "uk": "Медіа з публічних каналів"
    ],
    "Media in private channels": [
        "be": "Медыя з прыватных каналаў",
        "es": "Contenido multimedia de canales privados",
        "pt": "Mídia de canais privados",
        "uk": "Медіа з приватних каналів"
    ],
    "Media in public groups": [
        "be": "Медыя з публічных груп",
        "es": "Contenido multimedia de grupos públicos",
        "pt": "Mídia de grupos públicos",
        "uk": "Медіа з публічних груп"
    ],
    "Media in private groups": [
        "be": "Медыя з прыватных груп",
        "es": "Contenido multimedia de grupos privados",
        "pt": "Mídia de grupos privados",
        "uk": "Медіа з приватних груп"
    ],
    "Show Ghost Mode quick action (long-press Edit)": [
        "be": "Перамыкач рэжыму адлюстравання прывіда",
        "es": "Mostrar interruptor del modo fantasma",
        "pt": "Mostrar switch do modo Ghost",
        "uk": "Показати перемикач режиму примари"
    ],
    "Mark conversation as read after sending": [
        "be": "Адпраўляць статус «прачытана» пасля адказу",
        "es": "Enviar estado de lectura tras responder",
        "pt": "Enviar status da leitura após a resposta",
        "uk": "Відправляти статус «прочитано» тільки після відповіді"
    ],
    "Save message text revisions": [
        "be": "Захоўваць гісторыю правак",
        "es": "Guardar historial de edición",
        "pt": "Salvar histórico de edições",
        "uk": "Зберігати історію редагувань"
    ],
    "Save bot message revisions": [
        "be": "Захоўваць паведамленні ботаў",
        "es": "Guardar revisiones de mensajes de bots",
        "pt": "Salvar revisões de mensagens de bots",
        "uk": "Зберегти в діалогах з ботами"
    ],
    "Save deleted message text": [
        "be": "Захоўваць выдаленыя паведамленні",
        "es": "Guardar mensajes borrados",
        "pt": "Salvar mensagens excluídas",
        "uk": "Зберігати видалені повідомлення"
    ],
    "Preserve text formatting in history": [
        "be": "Захоўваць фарматаванне",
        "es": "Guardar formato",
        "pt": "Salvar formatação",
        "uk": "Зберігати форматування"
    ],
    "Save deleted-message reactions": [
        "be": "Захоўваць рэакцыі",
        "es": "Guardar reacciones",
        "pt": "Salvar reações",
        "uk": "Зберігати реакції"
    ],
    "Save cached media in message history": [
        "be": "Захоўваць медыя",
        "es": "Guardar multimedia",
        "pt": "Salvar mídia",
        "uk": "Зберігати медіа"
    ],
    "Archived from": [
        "be": "Архівавана з",
        "es": "Archivado desde",
        "pt": "Arquivado de",
        "uk": "Заархівовано з"
    ],
    "Local Premium limits": [
        "be": "Лакальны Telegram Premium",
        "es": "Telegram Premium local",
        "pt": "Local Telegram Premium",
        "uk": "Локальний Telegram Преміум"
    ],
    "Edited message label": [
        "be": "Адзнака аб змяненні",
        "es": "Marca de «editado»",
        "pt": "Marca editada",
        "uk": "Позначка «ред.»"
    ],
    "Deleted message mark": [
        "be": "Аддаленая адзнака",
        "es": "Marca de «eliminado»",
        "pt": "Marca da exclusão",
        "uk": "Позначка на видаленому повідомленні"
    ],
    "Add regular expression": [
        "be": "Дабавіць фільтр",
        "es": "Agregar filtro",
        "pt": "Adicionar filtro",
        "uk": "Додати фільтр"
    ],
    "Edit filter": [
        "be": "Адрэдагаваць фільтр",
        "es": "Editar filtro",
        "pt": "Editar filtro",
        "uk": "Змінити фільтр"
    ],
    "Enable message filters": [
        "be": "Фільтры паведамленняў",
        "es": "Filtros de mensajes",
        "pt": "Filtros de mensagens",
        "uk": "Фільтри повідомлень"
    ],
    "Saved deleted messages": [
        "be": "Захаваныя выдаленыя паведамленні",
        "es": "Mensajes eliminados guardados",
        "pt": "Mensagens excluídas salvas",
        "uk": "Збережені видалені повідомлення"
    ],
    "Up to 100 messages · 30 days": [
        "be": "Да 100 паведамленняў · 30 дзён",
        "es": "Hasta 100 mensajes · 30 días",
        "pt": "Até 100 mensagens · 30 dias",
        "uk": "До 100 повідомлень · 30 днів"
    ],
    "Clear": [
        "be": "Ачысціць",
        "es": "Borrar",
        "pt": "Limpar",
        "uk": "Очистити"
    ],
    "Select All": [
        "be": "Выбраць усё",
        "es": "Seleccionar todo",
        "pt": "Selecionar tudo",
        "uk": "Вибрати все"
    ],
    "Deselect All": [
        "be": "Зняць выбар",
        "es": "Deseleccionar todo",
        "pt": "Desmarcar tudo",
        "uk": "Зняти вибір"
    ],
    "Export": [
        "be": "Экспарт",
        "es": "Exportar",
        "pt": "Exportar",
        "uk": "Експорт"
    ],
    "Export encrypted AyuSync snapshot": ["be": "Экспартаваць зашыфраваны здымак AyuSync", "es": "Exportar instantánea cifrada de AyuSync", "pt": "Exportar snapshot criptografado do AyuSync", "uk": "Експортувати зашифрований знімок AyuSync"],
    "Choose a passphrase of at least 8 characters. Use the same passphrase when importing on your other device.": ["be": "Задайце пароль не карацейшы за 8 сімвалаў. Увядзіце яго ж пры імпарце на іншай прыладзе.", "es": "Elige una contraseña de al menos 8 caracteres. Usa la misma al importar en el otro dispositivo.", "pt": "Escolha uma senha com pelo menos 8 caracteres. Use a mesma ao importar no outro dispositivo.", "uk": "Задайте пароль завдовжки від 8 символів. Використайте його під час імпорту на іншому пристрої."],
    "Passphrase": ["be": "Пароль", "es": "Contraseña", "pt": "Senha", "uk": "Пароль"],
    "Passphrase too short": ["be": "Пароль занадта кароткі", "es": "Contraseña demasiado corta", "pt": "Senha muito curta", "uk": "Пароль закороткий"],
    "Use at least 8 characters.": ["be": "Выкарыстайце не менш за 8 сімвалаў.", "es": "Usa al menos 8 caracteres.", "pt": "Use pelo menos 8 caracteres.", "uk": "Використайте щонайменше 8 символів."],
    "Export failed": ["be": "Не ўдалося экспартаваць", "es": "Error al exportar", "pt": "Falha na exportação", "uk": "Не вдалося експортувати"],
    "Import encrypted AyuSync snapshot": ["be": "Імпартаваць зашыфраваны здымак AyuSync", "es": "Importar instantánea cifrada de AyuSync", "pt": "Importar snapshot criptografado do AyuSync", "uk": "Імпортувати зашифрований знімок AyuSync"],
    "Enter the passphrase used when exporting this file.": ["be": "Увядзіце пароль, зададзены пры экспарце файла.", "es": "Introduce la contraseña usada al exportar este archivo.", "pt": "Digite a senha usada ao exportar este arquivo.", "uk": "Введіть пароль, указаний під час експорту цього файлу."],
    "Continue": ["be": "Працягнуць", "es": "Continuar", "pt": "Continuar", "uk": "Продовжити"],
    "Import AyuSync history and read state locally?": ["be": "Імпартаваць гісторыю і стан прачытання AyuSync лакальна?", "es": "¿Importar localmente el historial y estado de lectura de AyuSync?", "pt": "Importar localmente o histórico e estado de leitura do AyuSync?", "uk": "Імпортувати локально історію та стан прочитання AyuSync?"],
    "Eligible text histories will be merged locally. Cloud chat read state only moves to fewer unread messages. No Telegram read receipts will be sent. Cached media is not included.": ["be": "Даступная тэкставая гісторыя аб'ядноўваецца лакальна. Стан прачытання воблачных чатаў змяняецца толькі ў бок меншай колькасці непрачытаных паведамленняў. Telegram не атрымае адзнак прачытання. Кэшаваныя медыя не ўключаюцца.", "es": "El historial de texto apto se combinará localmente. El estado de lectura solo reducirá mensajes sin leer. No se enviarán confirmaciones a Telegram. No se incluyen medios en caché.", "pt": "O histórico de texto elegível será mesclado localmente. O estado de leitura só reduz mensagens não lidas. Nenhuma confirmação será enviada ao Telegram. Mídia em cache não incluída.", "uk": "Доступну текстову історію буде об'єднано локально. Стан прочитання змінюється лише в бік меншої кількості непрочитаних повідомлень. Telegram не отримає відміток. Кешовані медіа не додаються."],
    "Only cloud chats with fewer unread messages in this file will change. No Telegram read receipts will be sent.": ["be": "Зменяцца толькі воблачныя чаты, дзе ў файле менш непрачытаных паведамленняў. Telegram не атрымае адзнак прачытання.", "es": "Solo cambiarán los chats en la nube con menos mensajes sin leer en el archivo. No se enviarán confirmaciones a Telegram.", "pt": "Só mudarão chats na nuvem com menos mensagens não lidas no arquivo. Nenhuma confirmação será enviada ao Telegram.", "uk": "Зміняться лише хмарні чати, де у файлі менше непрочитаних повідомлень. Telegram не отримає відміток прочитання."],
    "Apply": ["be": "Ужыць", "es": "Aplicar", "pt": "Aplicar", "uk": "Застосувати"],
    "This file belongs to a different Telegram account.": ["be": "Файл належыць іншаму акаўнту Telegram.", "es": "Este archivo pertenece a otra cuenta de Telegram.", "pt": "Este arquivo pertence a outra conta do Telegram.", "uk": "Цей файл належить іншому обліковому запису Telegram."],
    "AyuSync history and read state imported locally. No Telegram read receipts were sent.": ["be": "Гісторыя і стан прачытання AyuSync імпартаваны лакальна. Telegram не атрымаў адзнак прачытання.", "es": "Historial y estado de lectura de AyuSync importados localmente. No se enviaron confirmaciones a Telegram.", "pt": "Histórico e estado de leitura do AyuSync importados localmente. Nenhuma confirmação foi enviada ao Telegram.", "uk": "Історію та стан прочитання AyuSync імпортовано локально. Telegram не отримував відміток прочитання."],
    "Manual AyuSync transfer includes encrypted cloud read state and text edit/deletion history. Cached media is not included.": ["be": "Ручны перанос AyuSync уключае зашыфраваны стан прачытання воблачных чатаў і тэкставую гісторыю правак і выдаленняў. Кэшаваныя медыя не ўключаюцца.", "es": "La transferencia manual de AyuSync incluye estado de lectura cifrado e historial de edición y eliminación de texto. No incluye archivos multimedia en caché.", "pt": "A transferência manual do AyuSync inclui estado de leitura criptografado e histórico de edição e exclusão de texto. Não inclui mídia em cache.", "uk": "Ручне перенесення AyuSync містить зашифрований стан прочитання хмарних чатів і текстову історію редагувань та видалень. Кешовані медіафайли не додаються."],
    "AyuSync import": ["be": "Імпарт AyuSync", "es": "Importación de AyuSync", "pt": "Importação do AyuSync", "uk": "Імпорт AyuSync"],
    "Could not open AyuSync file": ["be": "Не ўдалося адкрыць файл AyuSync", "es": "No se pudo abrir el archivo AyuSync", "pt": "Não foi possível abrir o arquivo AyuSync", "uk": "Не вдалося відкрити файл AyuSync"],
    "The passphrase may be wrong or the file may be invalid.": ["be": "Пароль няправільны або файл пашкоджаны.", "es": "La contraseña puede ser incorrecta o el archivo no es válido.", "pt": "A senha pode estar incorreta ou o arquivo pode ser inválido.", "uk": "Пароль неправильний або файл пошкоджений."],
    "These account-local settings control filtered messages, scheduled sending, online visibility, read receipts, typing indicators, sponsored-message visibility, and text revision history. History is local, limited to 20 text revisions per message and 30 days, and excludes Secret Chats, protected messages, and messages with TTL or ephemeral attributes. Hiding sponsored messages affects display on this device only. Paused read-state operations remain pending locally and resume when re-enabled. Read-state files are manually encrypted and transferred between your devices. Import updates local cloud-chat read states only when the imported snapshot has fewer unread messages. It does not send Telegram read receipts. Automatic scheduling sends ordinary messages through Telegram's scheduled queue after 11 seconds.": ["be": "Гэтыя лакальныя налады кіруюць фільтрацыяй паведамленняў, адкладзенай адпраўкай, бачнасцю анлайн, адзнакамі прачытання, індыкатарамі набору, спонсарскімі паведамленнямі і гісторыяй правак. Гісторыя захоўваецца лакальна, да 20 правак на паведамленне і 30 дзён, без сакрэтных чатаў, абароненых паведамленняў і паведамленняў з TTL. Схаванне спонсарскіх паведамленняў дзейнічае толькі на гэтай прыладзе. Прыпыненыя аперацыі прачытання застаюцца лакальна і аднаўляюцца пасля ўключэння. Файлы стану прачытання шыфруюцца і перадаюцца ўручную паміж вашымі прыладамі. Імпарт абнаўляе лакальны стан хмарных чатаў толькі калі ў здымку менш непрачытаных паведамленняў. Telegram не атрымлівае адзнак прачытання. Адкладзеная адпраўка ставіць звычайныя паведамленні ў чаргу Telegram праз 11 секунд.", "es": "Estos ajustes locales controlan los filtros, el envío programado, la visibilidad en línea, las confirmaciones de lectura, los indicadores de escritura, los mensajes patrocinados y el historial de ediciones. El historial es local, limitado a 20 revisiones por mensaje y 30 días, y excluye chats secretos, mensajes protegidos y mensajes con TTL. Ocultar mensajes patrocinados solo afecta a este dispositivo. Las operaciones de lectura pausadas permanecen localmente y se reanudan al activarlas. Los archivos de estado de lectura se cifran y se transfieren manualmente entre tus dispositivos. La importación solo actualiza chats en la nube si la copia tiene menos mensajes sin leer. No envía confirmaciones a Telegram. La programación envía mensajes normales a la cola de Telegram tras 11 segundos.", "pt": "Estas configurações locais controlam filtros, envio agendado, visibilidade online, confirmações de leitura, indicadores de digitação, mensagens patrocinadas e histórico de edição. O histórico é local, limitado a 20 revisões por mensagem e 30 dias, e exclui chats secretos, mensagens protegidas e mensagens com TTL. Ocultar mensagens patrocinadas afeta apenas este dispositivo. Operações de leitura pausadas permanecem locais e são retomadas quando reativadas. Arquivos de estado de leitura são criptografados e transferidos manualmente entre seus dispositivos. A importação só atualiza chats na nuvem se a cópia tiver menos mensagens não lidas. Nenhuma confirmação é enviada ao Telegram. O agendamento envia mensagens comuns à fila do Telegram após 11 segundos.", "uk": "Ці локальні налаштування керують фільтрами повідомлень, відкладеним надсиланням, видимістю онлайн, відмітками прочитання, індикаторами набору, спонсорськими повідомленнями та історією редагувань. Історія зберігається локально, до 20 редакцій на повідомлення і 30 днів, без секретних чатів, захищених повідомлень і повідомлень із TTL. Приховування спонсорських повідомлень діє лише на цьому пристрої. Призупинені операції прочитання залишаються локально та відновлюються після ввімкнення. Файли стану прочитання шифруються і передаються вручну між вашими пристроями. Імпорт оновлює локальний стан хмарних чатів лише якщо у знімку менше непрочитаних повідомлень. Telegram не отримує відміток прочитання. Відкладене надсилання ставить звичайні повідомлення в чергу Telegram через 11 секунд."],
    "Send text": [
        "be": "Адправіць тэкст",
        "es": "Enviar texto",
        "pt": "Enviar texto",
        "uk": "Надіслати текст"
    ],
    "Share archive": [
        "be": "Падзяліцца архівам",
        "es": "Compartir archivo",
        "pt": "Compartilhar arquivo",
        "uk": "Поділитися архівом"
    ],
    "Send archived text and cached files to a Telegram chat, or export them to other apps.": [
        "be": "Адпраўце архіваваны тэкст і кэшаваныя файлы ў чат Telegram або экспартуйце іх у іншыя праграмы.",
        "es": "Envía el texto archivado y los archivos en caché a un chat de Telegram o expórtalos a otras aplicaciones.",
        "pt": "Envie o texto arquivado e os arquivos em cache para um chat do Telegram ou exporte-os para outros apps.",
        "uk": "Надішліть архівований текст і кешовані файли в чат Telegram або експортуйте їх до інших програм."
    ],
    "Send selected messages to Telegram": [
        "be": "Адправіць выбраныя паведамленні ў Telegram",
        "es": "Enviar mensajes seleccionados a Telegram",
        "pt": "Enviar mensagens selecionadas ao Telegram",
        "uk": "Надіслати вибрані повідомлення в Telegram"
    ],
    "Export text and files": [
        "be": "Экспартаваць тэкст і файлы",
        "es": "Exportar texto y archivos",
        "pt": "Exportar texto e arquivos",
        "uk": "Експортувати текст і файли"
    ],
    "Clear saved messages?": [
        "be": "Ачысціць архіў?",
        "es": "¿Borrar los mensajes guardados?",
        "pt": "Limpar as mensagens salvas?",
        "uk": "Очистити збережені повідомлення?"
    ],
    "Saved message text": [
        "be": "Захаваны тэкст паведамлення",
        "es": "Texto del mensaje guardado",
        "pt": "Texto da mensagem salva",
        "uk": "Збережений текст повідомлення"
    ],
    "Custom reaction": [
        "be": "Карыстальніцкая рэакцыя",
        "es": "Reacción personalizada",
        "pt": "Reação personalizada",
        "uk": "Власна реакція"
    ],
    "About AyuGram": [
        "be": "Пра AyuGram",
        "es": "Acerca de AyuGram",
        "pt": "Sobre AyuGram",
        "uk": "Про AyuGram"
    ],
    "Add filter": [
        "be": "Дадаць фільтр",
        "es": "Añadir filtro",
        "pt": "Adicionar filtro",
        "uk": "Додати фільтр"
    ],
    "All regular-expression filters will be removed. Your edited-message label will be kept.": [
        "be": "Усе фільтры рэгулярных выразаў будуць выдалены. Адзнака змененых паведамленняў застанецца.",
        "es": "Se eliminarán todos los filtros de expresiones regulares. Se conservará la etiqueta de mensajes editados.",
        "pt": "Todos os filtros de expressão regular serão removidos. A marca de mensagem editada será mantida.",
        "uk": "Усі фільтри регулярних виразів буде видалено. Позначка зміненого повідомлення залишиться."
    ],
    "Cancel": [
        "be": "Скасаваць",
        "es": "Cancelar",
        "pt": "Cancelar",
        "uk": "Скасувати"
    ],
    "Clear all message filters": [
        "be": "Ачысціць усе фільтры паведамленняў",
        "es": "Borrar todos los filtros de mensajes",
        "pt": "Limpar todos os filtros de mensagens",
        "uk": "Очистити всі фільтри повідомлень"
    ],
    "Clear message filters?": [
        "be": "Ачысціць фільтры паведамленняў?",
        "es": "¿Borrar los filtros de mensajes?",
        "pt": "Limpar os filtros de mensagens?",
        "uk": "Очистити фільтри повідомлень?"
    ],
    "Close": [
        "be": "Закрыць",
        "es": "Cerrar",
        "pt": "Fechar",
        "uk": "Закрити"
    ],
    "Delete": [
        "be": "Выдаліць",
        "es": "Eliminar",
        "pt": "Excluir",
        "uk": "Видалити"
    ],
    "Edited": [
        "be": "Зменена",
        "es": "Editado",
        "pt": "Editada",
        "uk": "Змінено"
    ],
    "Enter a regular expression. Unsafe patterns are rejected.": [
        "be": "Увядзіце рэгулярны выраз. Небяспечныя шаблоны адхіляюцца.",
        "es": "Introduce una expresión regular. Se rechazan los patrones inseguros.",
        "pt": "Insira uma expressão regular. Padrões inseguros são rejeitados.",
        "uk": "Введіть регулярний вираз. Небезпечні шаблони відхиляються."
    ],
    "Filter not saved": [
        "be": "Фільтр не захаваны",
        "es": "Filtro no guardado",
        "pt": "Filtro não salvo",
        "uk": "Фільтр не збережено"
    ],
    "Label not saved": [
        "be": "Адзнака не захавана",
        "es": "Etiqueta no guardada",
        "pt": "Marca não salva",
        "uk": "Позначку не збережено"
    ],
    "Leave empty to use Telegram's localized label. The value is stored only on this device for this account.": [
        "be": "Пакіньце поле пустым, каб выкарыстоўваць перакладзены тэкст Telegram. Значэнне захоўваецца толькі на гэтай прыладзе для гэтага акаўнта.",
        "es": "Déjalo vacío para usar la etiqueta traducida de Telegram. El valor se guarda solo en este dispositivo y para esta cuenta.",
        "pt": "Deixe vazio para usar o rótulo traduzido do Telegram. O valor fica salvo apenas neste dispositivo e nesta conta.",
        "uk": "Залиште поле порожнім, щоб використовувати перекладений текст Telegram. Значення зберігається лише на цьому пристрої для цього облікового запису."
    ],
    "Local Premium changes interface limits on this device only. It does not grant Telegram Premium, billing benefits, or server authorization. Telegram may reject premium-only operations.": [
        "be": "Лакальны Premium змяняе толькі абмежаванні інтэрфейсу на гэтай прыладзе. Ён не дае Telegram Premium, платных пераваг або серверных правоў. Telegram можа адхіляць Premium-аперацыі.",
        "es": "El Premium local solo cambia los límites de la interfaz en este dispositivo. No concede Telegram Premium, ventajas de pago ni autorización del servidor. Telegram puede rechazar operaciones Premium.",
        "pt": "O Premium local altera apenas os limites da interface neste dispositivo. Não concede Telegram Premium, benefícios pagos nem autorização do servidor. O Telegram pode rejeitar operações Premium.",
        "uk": "Локальний Premium змінює лише обмеження інтерфейсу на цьому пристрої. Він не надає Telegram Premium, платних переваг або серверних прав. Telegram може відхиляти Premium-операції."
    ],
    "Mark not saved": [
        "be": "Адзнака не захавана",
        "es": "Marca no guardada",
        "pt": "Marca não salva",
        "uk": "Позначку не збережено"
    ],
    "No saved messages are available.": [
        "be": "Захаваных паведамленняў няма.",
        "es": "No hay mensajes guardados disponibles.",
        "pt": "Não há mensagens salvas disponíveis.",
        "uk": "Збережених повідомлень немає."
    ],
    "Regular expression": [
        "be": "Рэгулярны выраз",
        "es": "Expresión regular",
        "pt": "Expressão regular",
        "uk": "Регулярний вираз"
    ],
    "Save": [
        "be": "Захаваць",
        "es": "Guardar",
        "pt": "Salvar",
        "uk": "Зберегти"
    ],
    "Send archived messages": [
        "be": "Адправіць архіваваныя паведамленні",
        "es": "Enviar mensajes archivados",
        "pt": "Enviar mensagens arquivadas",
        "uk": "Надіслати архівовані повідомлення"
    ],
    "Share": [
        "be": "Падзяліцца",
        "es": "Compartir",
        "pt": "Compartilhar",
        "uk": "Поділитися"
    ],
    "Telegram default": [
        "be": "Па змаўчанні Telegram",
        "es": "Valor predeterminado de Telegram",
        "pt": "Padrão do Telegram",
        "uk": "За замовчуванням Telegram"
    ],
    "The label must be 32 characters or fewer.": [
        "be": "Адзнака павінна змяшчаць не больш за 32 сімвалы.",
        "es": "La etiqueta debe tener 32 caracteres o menos.",
        "pt": "A marca deve ter no máximo 32 caracteres.",
        "uk": "Позначка має містити не більше ніж 32 символи."
    ],
    "This expression is invalid, empty, or outside the supported safe subset.": [
        "be": "Выраз памылковы, пусты або не ўваходзіць у падтрымліваемую бяспечную падмноства.",
        "es": "La expresión es inválida, está vacía o queda fuera del subconjunto seguro admitido.",
        "pt": "A expressão é inválida, está vazia ou fora do subconjunto seguro compatível.",
        "uk": "Вираз неправильний, порожній або не входить до підтримуваної безпечної підмножини."
    ],
    "This local marker appears in the deleted-message archive. Leave empty to restore the default broom mark.": [
        "be": "Гэтая лакальная адзнака паказваецца ў архіве выдаленых паведамленняў. Пакіньце поле пустым, каб вярнуць стандартную метку-венік.",
        "es": "Esta marca local aparece en el archivo de mensajes eliminados. Déjala vacía para restaurar la escoba predeterminada.",
        "pt": "Esta marca local aparece no arquivo de mensagens excluídas. Deixe vazia para restaurar a vassoura padrão.",
        "uk": "Ця локальна позначка показується в архіві видалених повідомлень. Залиште поле порожнім, щоб відновити стандартну мітлу."
    ],
    "Use up to 8 characters on one line.": [
        "be": "Выкарыстоўвайце да 8 сімвалаў у адным радку.",
        "es": "Usa hasta 8 caracteres en una línea.",
        "pt": "Use até 8 caracteres em uma linha.",
        "uk": "Використовуйте до 8 символів в одному рядку."
    ],
    "Filter": [
        "be": "Фільтр",
        "es": "Filtro",
        "pt": "Filtro",
        "uk": "Фільтр"
    ],
    "These account-local settings control filtered messages, scheduled sending, online visibility, read receipts, typing indicators, sponsored-message visibility, and text revision history. History is local, limited to 20 text revisions per message and 30 days, and excludes Secret Chats, protected messages, and messages with TTL or ephemeral attributes. Hiding sponsored messages affects display on this device only. Paused read-state operations remain pending locally and resume when re-enabled. Automatic scheduling sends ordinary messages through Telegram's scheduled queue after 11 seconds.": [
        "be": "Гэтыя лакальныя налады кіруюць фільтрацыяй паведамленняў, адкладзенай адпраўкай, статусам анлайн, адзнакамі прачытання, індыкатарам набору, паказам спонсарскіх паведамленняў і гісторыяй правак. Гісторыя захоўваецца толькі на прыладзе, абмежавана 20 версіямі на паведамленне і 30 днямі; Secret Chats, абароненыя паведамленні і паведамленні з TTL або эфемернымі атрыбутамі выключаны. Схаванне спонсарскіх паведамленняў дзейнічае толькі на гэтай прыладзе. Прыпыненыя аперацыі прачытання застаюцца лакальна ў чарзе і працягваюцца пасля паўторнага ўключэння. Звычайныя паведамленні можна аўтаматычна адпраўляць праз запланаваную чаргу Telegram праз 11 секунд.",
        "es": "Estos ajustes locales de la cuenta controlan el filtrado de mensajes, el envío programado, la visibilidad en línea, las confirmaciones de lectura, el indicador de escritura, los mensajes patrocinados y el historial de ediciones. El historial es local, admite hasta 20 versiones por mensaje y dura 30 días. Excluye chats secretos, mensajes protegidos y mensajes con TTL o atributos efímeros. Ocultar mensajes patrocinados solo afecta a este dispositivo. Las operaciones de lectura pausadas permanecen en la cola local y se reanudan al volver a activarlas. Los mensajes normales se envían automáticamente mediante la cola programada de Telegram tras 11 segundos.",
        "pt": "Estas configurações locais da conta controlam a filtragem de mensagens, o envio agendado, a visibilidade online, as confirmações de leitura, o indicador de digitação, as mensagens patrocinadas e o histórico de edições. O histórico é local, limitado a 20 versões por mensagem e 30 dias. Chats Secretos, mensagens protegidas e mensagens com TTL ou atributos efêmeros são excluídos. Ocultar mensagens patrocinadas afeta apenas este dispositivo. Operações de leitura pausadas permanecem na fila local e são retomadas quando reativadas. Mensagens comuns são enviadas automaticamente pela fila agendada do Telegram após 11 segundos.",
        "uk": "Ці локальні налаштування облікового запису керують фільтрацією повідомлень, відкладеним надсиланням, видимістю онлайн, сповіщеннями про прочитання, індикатором набору, спонсорованими повідомленнями та історією редагувань. Історія зберігається локально, містить до 20 версій повідомлення та зберігається 30 днів. Секретні чати, захищені повідомлення й повідомлення з TTL або тимчасовими атрибутами не включаються. Приховування спонсорованих повідомлень діє лише на цьому пристрої. Призупинені операції прочитання залишаються в локальній черзі та поновлюються після ввімкнення. Звичайні повідомлення автоматично надсилаються через чергу запланованих повідомлень Telegram через 11 секунд."
    ]
]

func ayuGramFilterString(_ english: String, _ russian: String) -> String {
    let language = Locale.preferredLanguages.first?.split(separator: "-").first.map(String.init) ?? "en"
    if language == "ru" {
        return russian
    }
    return ayuGramSettingsTranslations[english]?[language] ?? english
}

private func ayuGramLocalizedString(_ translations: [String: String]) -> String {
    let language = Locale.preferredLanguages.first?.split(separator: "-").first.map(String.init) ?? "en"
    return translations[language] ?? translations["en"] ?? ""
}

func ayuGramArchivedMessageAttachmentPaths(accountPeerId: Int64, messageId: String) -> [String] {
    let key = "ayugram.localMediaHistory.\(accountPeerId).\(messageId)"
    guard let applicationSupport = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask).first else {
        return []
    }
    let mediaRoot = applicationSupport
        .appendingPathComponent("AyuGramMessageHistory", isDirectory: true)
        .appendingPathComponent(String(accountPeerId), isDirectory: true)
        .appendingPathComponent("media", isDirectory: true)
        .standardizedFileURL.path + "/"
    return (UserDefaults.standard.stringArray(forKey: key) ?? []).filter { path in
        let standardizedPath = URL(fileURLWithPath: path).standardizedFileURL.path
        return standardizedPath.hasPrefix(mediaRoot) && FileManager.default.fileExists(atPath: standardizedPath)
    }
}

func ayuGramClearArchivedMessageAttachments(accountPeerId: Int64) {
    AyuGramLocalFilterStore(accountPeerId: accountPeerId).clearArchivedMedia()
}

func ayuGramPruneArchivedMessageAttachments(accountPeerId: Int64, now: Date = Date()) {
    guard let applicationSupport = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask).first else {
        return
    }
    let mediaDirectory = applicationSupport
        .appendingPathComponent("AyuGramMessageHistory", isDirectory: true)
        .appendingPathComponent(String(accountPeerId), isDirectory: true)
        .appendingPathComponent("media", isDirectory: true)
        .standardizedFileURL
    guard let files = try? FileManager.default.contentsOfDirectory(at: mediaDirectory, includingPropertiesForKeys: [.contentModificationDateKey, .fileSizeKey], options: [.skipsHiddenFiles]) else {
        return
    }

    let cutoff = now.addingTimeInterval(-30 * 24 * 60 * 60)
    let datedFiles = files.compactMap { url -> (URL, Date, Int64)? in
        let standardizedURL = url.standardizedFileURL
        guard standardizedURL.deletingLastPathComponent() == mediaDirectory,
              let values = try? standardizedURL.resourceValues(forKeys: [.contentModificationDateKey, .fileSizeKey]),
              let modified = values.contentModificationDate else {
            return nil
        }
        return (standardizedURL, modified, Int64(values.fileSize ?? 0))
    }.sorted { $0.1 < $1.1 }

    var totalSize = datedFiles.reduce(Int64(0)) { $0 + $1.2 }
    var removedPaths = Set<String>()
    for (url, modified, size) in datedFiles {
        if modified < cutoff || totalSize > 100 * 1024 * 1024 {
            try? FileManager.default.removeItem(at: url)
            totalSize = max(0, totalSize - size)
            removedPaths.insert(url.path)
        }
    }

    let keyPrefix = "ayugram.localMediaHistory.\(accountPeerId)."
    for key in UserDefaults.standard.dictionaryRepresentation().keys where key.hasPrefix(keyPrefix) {
        let paths = (UserDefaults.standard.stringArray(forKey: key) ?? []).filter { path in
            let url = URL(fileURLWithPath: path).standardizedFileURL
            return url.deletingLastPathComponent() == mediaDirectory &&
                !removedPaths.contains(url.path) && FileManager.default.fileExists(atPath: url.path)
        }
        if paths.isEmpty {
            UserDefaults.standard.removeObject(forKey: key)
        } else {
            UserDefaults.standard.set(paths, forKey: key)
        }
    }
}

private struct AyuGramFilterSettingsState: Equatable {
    var configuration: AyuGramLocalFilterConfiguration
}

private struct AyuGramDisplayedDeletedMessage: Codable {
    let messageId: String
    let peerTitle: String
    let authorTitle: String?
    let timestamp: Int32
    let savedAt: Int64
    let text: String
    let entities: [MessageTextEntity]?
    let reactions: [MessageReaction]?
    let groupingId: Int64?
}

private func ayuGramArchivedMimeType(path: String) -> String {
    switch URL(fileURLWithPath: path).pathExtension.lowercased() {
    case "jpg", "jpeg": return "image/jpeg"
    case "png": return "image/png"
    case "gif": return "image/gif"
    case "mp4": return "video/mp4"
    case "mov": return "video/quicktime"
    case "mp3": return "audio/mpeg"
    case "m4a": return "audio/mp4"
    case "ogg": return "audio/ogg"
    case "pdf": return "application/pdf"
    case "txt": return "text/plain"
    default: return "application/octet-stream"
    }
}

private func ayuGramEnqueueArchivedMessages(records: [AyuGramDisplayedDeletedMessage], accountPeerId: Int64, threadId: Int64?) -> [EnqueueMessage] {
    var messages: [EnqueueMessage] = []
    var groupingMediaCounts: [Int64: Int] = [:]
    for record in records {
        guard let groupingId = record.groupingId else { continue }
        groupingMediaCounts[groupingId, default: 0] += ayuGramArchivedMessageAttachmentPaths(accountPeerId: accountPeerId, messageId: record.messageId).count
    }
    var groupingKeys: [Int64: [Int64]] = [:]
    for (groupingId, count) in groupingMediaCounts where count > 1 {
        groupingKeys[groupingId] = (0 ..< ((count + 9) / 10)).map { _ in Int64.random(in: Int64.min ..< Int64.max) }
    }
    var groupingOffsets: [Int64: Int] = [:]
    for record in records {
        let paths = ayuGramArchivedMessageAttachmentPaths(accountPeerId: accountPeerId, messageId: record.messageId)
        guard !record.text.isEmpty || !paths.isEmpty else { continue }
        let timestamp = DateFormatter.localizedString(
            from: Date(timeIntervalSince1970: TimeInterval(record.timestamp)),
            dateStyle: .medium,
            timeStyle: .short
        )
        let author = record.authorTitle.map { " · \($0)" } ?? ""
        let sourceText = "\(ayuGramFilterString("Archived from", "Архивировано из")) \(record.peerTitle)\(author) · \(timestamp)"
        messages.append(.message(text: sourceText, attributes: [], inlineStickers: [:], mediaReference: nil, threadId: threadId, replyToMessageId: nil, replyToStoryId: nil, localGroupingKey: nil, correlationId: nil, bubbleUpEmojiOrStickersets: []))
        if paths.isEmpty {
            var attributes: [MessageAttribute] = []
            if let entities = record.entities, !entities.isEmpty {
                attributes.append(TextEntitiesMessageAttribute(entities: entities))
            }
            messages.append(.message(text: record.text, attributes: attributes, inlineStickers: [:], mediaReference: nil, threadId: threadId, replyToMessageId: nil, replyToStoryId: nil, localGroupingKey: nil, correlationId: nil, bubbleUpEmojiOrStickersets: []))
            continue
        }

        let textFitsMediaCaption = record.text.utf16.count <= 1024
        if !record.text.isEmpty && !textFitsMediaCaption {
            var attributes: [MessageAttribute] = []
            if let entities = record.entities, !entities.isEmpty {
                attributes.append(TextEntitiesMessageAttribute(entities: entities))
            }
            messages.append(.message(text: record.text, attributes: attributes, inlineStickers: [:], mediaReference: nil, threadId: threadId, replyToMessageId: nil, replyToStoryId: nil, localGroupingKey: nil, correlationId: nil, bubbleUpEmojiOrStickersets: []))
        }

        var didEnqueueMedia = false
        var didAttachText = false
        for path in paths {
            guard let fileAttributes = try? FileManager.default.attributesOfItem(atPath: path),
                  let size = (fileAttributes[.size] as? NSNumber)?.int64Value,
                  size > 0 else {
                continue
            }
            let fileId = Int64.random(in: Int64.min ... Int64.max)
            let resource = LocalFileReferenceMediaResource(localFilePath: path, randomId: fileId)
            let file = TelegramMediaFile(
                fileId: EngineMedia.Id(namespace: Namespaces.Media.LocalFile, id: fileId),
                partialReference: nil,
                resource: resource,
                previewRepresentations: [],
                videoThumbnails: [],
                immediateThumbnailData: nil,
                mimeType: ayuGramArchivedMimeType(path: path),
                size: size,
                attributes: [.FileName(fileName: URL(fileURLWithPath: path).lastPathComponent)],
                alternativeRepresentations: []
            )
            var attributes: [MessageAttribute] = []
            let attachText = textFitsMediaCaption && !didAttachText
            if attachText, let entities = record.entities, !entities.isEmpty {
                attributes.append(TextEntitiesMessageAttribute(entities: entities))
            }
            let localGroupingKey: Int64?
            if let groupingId = record.groupingId, let keys = groupingKeys[groupingId], !keys.isEmpty {
                let offset = groupingOffsets[groupingId, default: 0]
                localGroupingKey = keys[min(offset / 10, keys.count - 1)]
                groupingOffsets[groupingId] = offset + 1
            } else {
                localGroupingKey = nil
            }
            messages.append(.message(
                text: attachText ? record.text : "",
                attributes: attributes,
                inlineStickers: [:],
                mediaReference: AnyMediaReference.standalone(media: file),
                threadId: threadId,
                replyToMessageId: nil,
                replyToStoryId: nil,
                localGroupingKey: localGroupingKey,
                correlationId: nil,
                bubbleUpEmojiOrStickersets: []
            ))
            didEnqueueMedia = true
            didAttachText = didAttachText || attachText
        }
        if !didEnqueueMedia && !record.text.isEmpty && textFitsMediaCaption {
            var attributes: [MessageAttribute] = []
            if let entities = record.entities, !entities.isEmpty {
                attributes.append(TextEntitiesMessageAttribute(entities: entities))
            }
            messages.append(.message(text: record.text, attributes: attributes, inlineStickers: [:], mediaReference: nil, threadId: threadId, replyToMessageId: nil, replyToStoryId: nil, localGroupingKey: nil, correlationId: nil, bubbleUpEmojiOrStickersets: []))
        }
    }
    return messages
}

public final class AyuGramArchivedMessageTextController: UIViewController {
    private let context: AccountContext
    private let archivedText: NSAttributedString
    private let attachmentPaths: [String]
    private var customEmojiFiles: [Int64: TelegramMediaFile] = [:]
    private let customEmojiDisposable = MetaDisposable()
    private lazy var customEmojiContainer = CustomEmojiContainerView(emojiViewProvider: { [weak self] emoji in
        guard let self, let file = self.customEmojiFiles[emoji.fileId] else { return nil }
        return EmojiTextAttachmentView(context: self.context, userLocation: .other, emoji: emoji, file: file, cache: self.context.animationCache, renderer: self.context.animationRenderer, placeholderColor: UIColor.secondarySystemBackground, pointSize: CGSize(width: 24, height: 24))
    })

    public init(context: AccountContext, title: String, text: String, entities: [MessageTextEntity], attachmentPaths: [String] = []) {
        self.context = context
        self.attachmentPaths = attachmentPaths.filter { FileManager.default.fileExists(atPath: $0) }
        let value = NSMutableAttributedString(string: text, attributes: [
            .font: UIFont.preferredFont(forTextStyle: .body),
            .foregroundColor: UIColor.label
        ])
        let source = text as NSString
        for entity in entities {
            let lower = min(max(entity.range.lowerBound, 0), source.length)
            let upper = min(max(entity.range.upperBound, lower), source.length)
            guard upper > lower else { continue }
            let range = NSRange(location: lower, length: upper - lower)
            switch entity.type {
            case .Code, .Pre:
                let font = (value.attribute(.font, at: lower, effectiveRange: nil) as? UIFont) ?? UIFont.preferredFont(forTextStyle: .body)
                value.addAttribute(.font, value: UIFont.monospacedSystemFont(ofSize: font.pointSize, weight: .regular), range: range)
            case .Bold, .Italic:
                let font = (value.attribute(.font, at: lower, effectiveRange: nil) as? UIFont) ?? UIFont.preferredFont(forTextStyle: .body)
                var traits = font.fontDescriptor.symbolicTraits
                if entity.type == .Bold { traits.insert(.traitBold) }
                if entity.type == .Italic { traits.insert(.traitItalic) }
                if let descriptor = font.fontDescriptor.withSymbolicTraits(traits) {
                    value.addAttribute(.font, value: UIFont(descriptor: descriptor, size: font.pointSize), range: range)
                }
            case .Underline:
                value.addAttribute(.underlineStyle, value: NSUnderlineStyle.single.rawValue, range: range)
            case .Strikethrough:
                value.addAttribute(.strikethroughStyle, value: NSUnderlineStyle.single.rawValue, range: range)
            case let .BlockQuote(isCollapsed):
                let paragraph = NSMutableParagraphStyle()
                paragraph.firstLineHeadIndent = 12
                paragraph.headIndent = 12
                paragraph.paragraphSpacing = isCollapsed ? 2 : 8
                value.addAttribute(.paragraphStyle, value: paragraph, range: range)
                value.addAttribute(.foregroundColor, value: UIColor.secondaryLabel, range: range)
            case let .TextUrl(url):
                if let parsed = URL(string: url), ["https", "http"].contains(parsed.scheme?.lowercased() ?? "") {
                    value.addAttribute(.link, value: parsed, range: range)
                }
            case .Spoiler:
                value.addAttribute(.foregroundColor, value: UIColor.secondaryLabel, range: range)
                value.addAttribute(.backgroundColor, value: UIColor.secondaryLabel.withAlphaComponent(0.18), range: range)
            case let .CustomEmoji(_, fileId):
                value.addAttribute(.ayuGramCustomEmojiFileId, value: NSNumber(value: fileId), range: range)
            default:
                break
            }
        }
        self.archivedText = value
        super.init(nibName: nil, bundle: nil)
        self.title = title
    }

    required init?(coder: NSCoder) {
        fatalError("init(coder:) has not been implemented")
    }

    public override func viewDidLoad() {
        super.viewDidLoad()
        self.view.backgroundColor = .systemBackground
        self.navigationItem.largeTitleDisplayMode = .never
        let close = UIBarButtonItem(barButtonSystemItem: .done, target: self, action: #selector(self.dismissViewer))
        if !self.attachmentPaths.isEmpty || !self.archivedText.string.isEmpty {
            let attachments = UIBarButtonItem(title: ayuGramFilterString("Share", "Поделиться"), style: .plain, target: self, action: #selector(self.shareArchivedMessage))
            self.navigationItem.rightBarButtonItems = [close, attachments]
        } else {
            self.navigationItem.rightBarButtonItem = close
        }
        let textView = UITextView()
        textView.translatesAutoresizingMaskIntoConstraints = false
        textView.isEditable = false
        textView.isSelectable = true
        textView.dataDetectorTypes = []
        textView.adjustsFontForContentSizeCategory = true
        textView.backgroundColor = .clear
        textView.attributedText = self.archivedText
        self.view.addSubview(textView)
        self.customEmojiContainer.translatesAutoresizingMaskIntoConstraints = false
        self.customEmojiContainer.isUserInteractionEnabled = false
        self.view.addSubview(self.customEmojiContainer)
        NSLayoutConstraint.activate([
            textView.leadingAnchor.constraint(equalTo: self.view.leadingAnchor),
            textView.trailingAnchor.constraint(equalTo: self.view.trailingAnchor),
            textView.topAnchor.constraint(equalTo: self.view.safeAreaLayoutGuide.topAnchor),
            textView.bottomAnchor.constraint(equalTo: self.view.safeAreaLayoutGuide.bottomAnchor)
        ])
        self.resolveCustomEmojis()
    }

    private func resolveCustomEmojis() {
        let text = self.archivedText
        var fileIds = Set<Int64>()
        text.enumerateAttribute(.ayuGramCustomEmojiFileId, in: NSRange(location: 0, length: text.length)) { value, _, _ in
            if let number = value as? NSNumber { fileIds.insert(number.int64Value) }
        }
        guard !fileIds.isEmpty else { return }
        self.customEmojiDisposable.set((self.context.engine.stickers.resolveInlineStickers(fileIds: Array(fileIds))
        |> deliverOnMainQueue).start(next: { [weak self] files in
            guard let self else { return }
            self.customEmojiFiles = files
            self.view.setNeedsLayout()
        }))
    }

    public override func viewDidLayoutSubviews() {
        super.viewDidLayoutSubviews()
        self.customEmojiContainer.frame = self.view.bounds
        guard let textView = self.view.subviews.compactMap({ $0 as? UITextView }).first else { return }
        let layoutManager = textView.layoutManager
        let textContainer = textView.textContainer
        layoutManager.ensureLayout(for: textContainer)
        let fontSize = UIFont.preferredFont(forTextStyle: .body).pointSize
        var emojiRects: [(CGRect, ChatTextInputTextCustomEmojiAttribute, CGFloat)] = []
        self.archivedText.enumerateAttribute(.ayuGramCustomEmojiFileId, in: NSRange(location: 0, length: self.archivedText.length)) { [weak self] value, range, _ in
            guard let self, let number = value as? NSNumber, let file = self.customEmojiFiles[number.int64Value] else { return }
            let glyphRange = layoutManager.glyphRange(forCharacterRange: range, actualCharacterRange: nil)
            var rect = layoutManager.boundingRect(forGlyphRange: glyphRange, in: textContainer)
            rect.origin.x += textView.frame.minX + textView.textContainerInset.left
            rect.origin.y += textView.frame.minY + textView.textContainerInset.top
            emojiRects.append((rect, ChatTextInputTextCustomEmojiAttribute(interactivelySelectedFromPackId: nil, fileId: file.fileId.id, file: file), fontSize))
        }
        self.customEmojiContainer.update(fontSize: fontSize, textColor: UIColor.label, emojiRects: emojiRects)
    }

    deinit {
        self.customEmojiDisposable.dispose()
    }

    @objc private func dismissViewer() {
        self.dismiss(animated: true)
    }

    @objc private func shareArchivedMessage() {
        let urls = self.attachmentPaths.map { URL(fileURLWithPath: $0) }
        var activityItems: [Any] = []
        if !self.archivedText.string.isEmpty {
            activityItems.append(self.archivedText.string)
        }
        activityItems.append(contentsOf: urls)
        guard !activityItems.isEmpty else { return }
        let controller = UIActivityViewController(activityItems: activityItems, applicationActivities: nil)
        if let popover = controller.popoverPresentationController {
            popover.sourceView = self.view
            popover.sourceRect = CGRect(x: self.view.bounds.midX, y: self.view.bounds.midY, width: 1, height: 1)
        }
        self.present(controller, animated: true)
    }
}

private extension NSAttributedString.Key {
    static let ayuGramCustomEmojiFileId = NSAttributedString.Key("AyuGramCustomEmojiFileId")
}

private final class AyuGramDeletedHistoryCell: UITableViewCell {
    override init(style: UITableViewCell.CellStyle, reuseIdentifier: String?) {
        super.init(style: .subtitle, reuseIdentifier: reuseIdentifier)
    }

    required init?(coder: NSCoder) {
        super.init(coder: coder)
    }
}

private final class AyuGramDeletedHistoryController: UITableViewController {
    private let context: AccountContext
    private let records: [AyuGramDisplayedDeletedMessage]
    private let accountPeerId: Int64
    private let deletedMark: String
    private let onClear: () -> Void
    private let sendArchivedText: ([AyuGramDisplayedDeletedMessage]) -> Void
    private var shareButton: UIBarButtonItem!
    private var selectAllButton: UIBarButtonItem!

    init(context: AccountContext, records: [AyuGramDisplayedDeletedMessage], accountPeerId: Int64, deletedMark: String, onClear: @escaping () -> Void, sendArchivedText: @escaping ([AyuGramDisplayedDeletedMessage]) -> Void) {
        self.context = context
        self.records = records.sorted(by: { $0.savedAt > $1.savedAt })
        self.accountPeerId = accountPeerId
        self.deletedMark = deletedMark
        self.onClear = onClear
        self.sendArchivedText = sendArchivedText
        super.init(style: .insetGrouped)
    }

    required init?(coder: NSCoder) {
        fatalError("init(coder:) has not been implemented")
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        self.title = ayuGramFilterString("Saved deleted messages", "Архив удалённых сообщений")
        self.navigationItem.prompt = ayuGramFilterString("Up to 100 messages · 30 days", "До 100 сообщений · 30 дней")
        self.navigationItem.largeTitleDisplayMode = .never
        self.navigationItem.leftBarButtonItem = UIBarButtonItem(barButtonSystemItem: .done, target: self, action: #selector(self.close))
        self.navigationItem.rightBarButtonItem = self.editButtonItem
        self.tableView.allowsMultipleSelectionDuringEditing = true
        self.tableView.register(AyuGramDeletedHistoryCell.self, forCellReuseIdentifier: "AyuGramDeletedHistory")

        let clearButton = UIBarButtonItem(title: ayuGramFilterString("Clear", "Очистить"), style: .plain, target: self, action: #selector(self.confirmClear))
        self.selectAllButton = UIBarButtonItem(title: ayuGramFilterString("Select All", "Выбрать всё"), style: .plain, target: self, action: #selector(self.toggleSelectAll))
        self.shareButton = UIBarButtonItem(title: ayuGramFilterString("Export", "Экспорт"), style: .done, target: self, action: #selector(self.shareSelected))
        self.toolbarItems = [clearButton, UIBarButtonItem(barButtonSystemItem: .flexibleSpace, target: nil, action: nil), self.selectAllButton, self.shareButton]
        self.navigationController?.isToolbarHidden = false
        self.updateSelectionControls()
    }

    override func setEditing(_ editing: Bool, animated: Bool) {
        super.setEditing(editing, animated: animated)
        self.updateSelectionControls()
    }

    override func tableView(_ tableView: UITableView, numberOfRowsInSection section: Int) -> Int {
        return self.records.count
    }

    override func tableView(_ tableView: UITableView, cellForRowAt indexPath: IndexPath) -> UITableViewCell {
        let cell = tableView.dequeueReusableCell(withIdentifier: "AyuGramDeletedHistory", for: indexPath)
        let record = self.records[indexPath.row]
        let formatter = DateFormatter()
        formatter.dateStyle = .medium
        formatter.timeStyle = .short
        let author = record.authorTitle.map { " · \($0)" } ?? ""
        cell.textLabel?.text = "\(self.deletedMark) \(record.peerTitle)\(author) · \(formatter.string(from: Date(timeIntervalSince1970: TimeInterval(record.timestamp))))"
        cell.textLabel?.numberOfLines = 1
        cell.detailTextLabel?.text = self.recordText(record)
        cell.detailTextLabel?.numberOfLines = 2
        cell.detailTextLabel?.lineBreakMode = .byTruncatingTail
        cell.accessoryType = self.isEditing ? .none : .disclosureIndicator
        cell.selectionStyle = .default
        return cell
    }

    override func tableView(_ tableView: UITableView, didSelectRowAt indexPath: IndexPath) {
        if self.isEditing {
            self.updateSelectionControls()
            return
        }
        tableView.deselectRow(at: indexPath, animated: true)
        let record = self.records[indexPath.row]
        let author = record.authorTitle.map { " · \($0)" } ?? ""
        let detail = AyuGramArchivedMessageTextController(context: self.context, title: "\(self.deletedMark) \(record.peerTitle)\(author)", text: self.recordText(record), entities: record.entities ?? [], attachmentPaths: ayuGramArchivedMessageAttachmentPaths(accountPeerId: self.accountPeerId, messageId: record.messageId))
        let sendText = UIBarButtonItem(title: ayuGramFilterString("Send text", "Отправить текст"), style: .plain, target: self, action: #selector(self.sendSelectedText(_:)))
        sendText.tag = indexPath.row
        detail.navigationItem.rightBarButtonItem = sendText
        self.navigationController?.pushViewController(detail, animated: true)
    }

    override func tableView(_ tableView: UITableView, didDeselectRowAt indexPath: IndexPath) {
        self.updateSelectionControls()
    }

    private func recordText(_ record: AyuGramDisplayedDeletedMessage) -> String {
        guard let reactionText = self.reactionSummary(record) else {
            return record.text
        }
        return record.text.isEmpty ? reactionText : "\(record.text)\n\n\(reactionText)"
    }

    private func reactionSummary(_ record: AyuGramDisplayedDeletedMessage) -> String? {
        let reactionText = (record.reactions ?? []).map { reaction -> String in
            let selected = reaction.isSelected ? " ✓" : ""
            switch reaction.value {
            case let .builtin(emoji): return "\(emoji)\(selected) \(reaction.count)"
            case let .custom(fileId):
                let label = ayuGramFilterString("Custom reaction", "Пользовательская реакция")
                return "\(label) \(fileId)\(selected) · \(reaction.count)"
            case .stars: return "⭐️\(selected) \(reaction.count)"
            }
        }.joined(separator: "   ")
        return reactionText.isEmpty ? nil : reactionText
    }

    @objc private func sendSelectedText(_ sender: UIBarButtonItem) {
        guard self.records.indices.contains(sender.tag) else { return }
        self.sendArchivedText([self.records[sender.tag]])
    }

    private func updateSelectionControls() {
        let count = self.tableView.indexPathsForSelectedRows?.count ?? 0
        self.selectAllButton?.isEnabled = self.isEditing
        self.shareButton?.isEnabled = self.isEditing && count > 0
        self.selectAllButton?.title = count == self.records.count ? ayuGramFilterString("Deselect All", "Снять выбор") : ayuGramFilterString("Select All", "Выбрать всё")
    }

    @objc private func close() {
        self.dismiss(animated: true)
    }

    @objc private func toggleSelectAll() {
        guard self.isEditing else { return }
        let selected = Set(self.tableView.indexPathsForSelectedRows ?? [])
        if selected.count == self.records.count {
            for indexPath in selected {
                self.tableView.deselectRow(at: indexPath, animated: false)
            }
        } else {
            for index in self.records.indices {
                self.tableView.selectRow(at: IndexPath(row: index, section: 0), animated: false, scrollPosition: .none)
            }
        }
        self.updateSelectionControls()
    }

    @objc private func shareSelected() {
        guard self.isEditing else { return }
        let selectedRows = (self.tableView.indexPathsForSelectedRows ?? []).sorted(by: { $0.row > $1.row })
        let selectedRecords = selectedRows.map { self.records[$0.row] }.sorted(by: { $0.savedAt < $1.savedAt })
        guard !selectedRecords.isEmpty else { return }
        let alert = UIAlertController(title: ayuGramFilterString("Share archive", "Поделиться архивом"), message: ayuGramFilterString("Send archived text and cached files to a Telegram chat, or export them to other apps.", "Отправьте сохранённый текст и кэшированные файлы в чат Telegram или экспортируйте их в другие приложения."), preferredStyle: .actionSheet)
        alert.addAction(UIAlertAction(title: ayuGramFilterString("Send selected messages to Telegram", "Отправить выбранное в Telegram"), style: .default, handler: { [weak self] _ in
            guard let self else { return }
            guard selectedRecords.contains(where: { !$0.text.isEmpty || !ayuGramArchivedMessageAttachmentPaths(accountPeerId: self.accountPeerId, messageId: $0.messageId).isEmpty }) else { return }
            self.sendArchivedText(selectedRecords)
        }))
        alert.addAction(UIAlertAction(title: ayuGramFilterString("Export text and files", "Экспортировать текст и файлы"), style: .default, handler: { [weak self] _ in
            self?.presentShareSheet(for: selectedRecords)
        }))
        alert.addAction(UIAlertAction(title: ayuGramFilterString("Cancel", "Отмена"), style: .cancel))
        if let popover = alert.popoverPresentationController {
            popover.barButtonItem = self.shareButton
        }
        self.present(alert, animated: true)
    }

    private func presentShareSheet(for selectedRecords: [AyuGramDisplayedDeletedMessage]) {
        let formatter = DateFormatter()
        formatter.dateStyle = .medium
        formatter.timeStyle = .short
        let sharedText = selectedRecords.map { record -> String in
            let timestamp = formatter.string(from: Date(timeIntervalSince1970: TimeInterval(record.timestamp)))
            let author = record.authorTitle.map { " · \($0)" } ?? ""
            return "\(self.deletedMark) \(record.peerTitle)\(author) · \(timestamp)\n\(self.recordText(record))"
        }.joined(separator: "\n\n")
        var activityItems: [Any] = [sharedText]
        for record in selectedRecords {
            activityItems.append(contentsOf: ayuGramArchivedMessageAttachmentPaths(accountPeerId: self.accountPeerId, messageId: record.messageId).map { URL(fileURLWithPath: $0) })
        }
        let controller = UIActivityViewController(activityItems: activityItems, applicationActivities: nil)
        if let popover = controller.popoverPresentationController {
            popover.sourceView = self.view
            popover.sourceRect = CGRect(x: self.view.bounds.midX, y: self.view.bounds.midY, width: 1, height: 1)
        }
        self.present(controller, animated: true)
    }

    @objc private func confirmClear() {
        let alert = UIAlertController(title: ayuGramFilterString("Clear saved messages?", "Очистить архив?"), message: nil, preferredStyle: .alert)
        alert.addAction(UIAlertAction(title: ayuGramFilterString("Cancel", "Отмена"), style: .cancel))
        alert.addAction(UIAlertAction(title: ayuGramFilterString("Clear", "Очистить"), style: .destructive, handler: { [weak self] _ in
            guard let self else { return }
            self.onClear()
            self.dismiss(animated: true)
        }))
        self.present(alert, animated: true)
    }
}

private final class AyuGramFilterSettingsArguments {
    let update: ((inout AyuGramLocalFilterConfiguration) -> Void) -> Void
    let editPattern: (Int?) -> Void
    let editEditedMessageLabel: () -> Void
    let editDeletedMessageMark: () -> Void
    let clearFilters: () -> Void
    let showAbout: () -> Void
    let showDeletedHistory: () -> Void
    let exportReadState: () -> Void
    let importReadState: () -> Void

    init(update: @escaping ((inout AyuGramLocalFilterConfiguration) -> Void) -> Void, editPattern: @escaping (Int?) -> Void, editEditedMessageLabel: @escaping () -> Void, editDeletedMessageMark: @escaping () -> Void, clearFilters: @escaping () -> Void, showAbout: @escaping () -> Void, showDeletedHistory: @escaping () -> Void, exportReadState: @escaping () -> Void, importReadState: @escaping () -> Void) {
        self.update = update
        self.editPattern = editPattern
        self.editEditedMessageLabel = editEditedMessageLabel
        self.editDeletedMessageMark = editDeletedMessageMark
        self.clearFilters = clearFilters
        self.showAbout = showAbout
        self.showDeletedHistory = showDeletedHistory
        self.exportReadState = exportReadState
        self.importReadState = importReadState
    }
}

private enum AyuGramFilterSettingsEntry: ItemListNodeEntry {
    case enabled(Bool)
    case chats(Bool)
    case caseInsensitive(Bool)
    case automaticallyScheduleMessages(Bool)
    case sendOnlinePackets(Bool)
    case sendReadPackets(Bool)
    case sendUploadProgress(Bool)
    case sendOfflinePacketAfterOnline(Bool)
    case ghostMode(Bool)
    case showGhostToggleInDrawer(Bool)
    case markReadAfterSend(Bool)
    case hideSponsoredMessages(Bool)
    case saveMessagesHistory(Bool)
    case saveForBots(Bool)
    case saveDeletedMessages(Bool)
    case deletedHistory
    case saveFormatting(Bool)
    case saveReactions(Bool)
    case saveMedia(Bool)
    case saveMediaInPrivateChats(Bool)
    case saveMediaInPublicChannels(Bool)
    case saveMediaInPrivateChannels(Bool)
    case saveMediaInPublicGroups(Bool)
    case saveMediaInPrivateGroups(Bool)
    case localPremium(Bool)
    case editedMessageLabel(String)
    case deletedMessageMark(String)
    case pattern(Int, String)
    case add
    case clear
    case explanation(String)
    case localPremiumExplanation
    case exportReadState
    case importReadState
    case about

    var section: ItemListSectionId { 0 }

    var stableId: Int {
        switch self {
        case .enabled: return 0
        case .chats: return 1
        case .caseInsensitive: return 2
        case .automaticallyScheduleMessages: return 4
        case .sendOnlinePackets: return 5
        case .sendReadPackets: return 6
        case .sendUploadProgress: return 7
        case .sendOfflinePacketAfterOnline: return 8
        case .ghostMode: return 9
        case .showGhostToggleInDrawer: return 21
        case .markReadAfterSend: return 10
        case .hideSponsoredMessages: return 11
        case .saveMessagesHistory: return 12
        case .saveForBots: return 13
        case .saveDeletedMessages: return 14
        case .deletedHistory: return 15
        case .saveFormatting: return 16
        case .editedMessageLabel: return 3
        case .deletedMessageMark: return 18
        case .saveReactions: return 19
        case .saveMedia: return 22
        case .saveMediaInPrivateChats: return 23
        case .saveMediaInPublicChannels: return 24
        case .saveMediaInPrivateChannels: return 25
        case .saveMediaInPublicGroups: return 26
        case .saveMediaInPrivateGroups: return 27
        case .localPremium: return 20
        case let .pattern(index, _): return 100 + index
        case .add: return 1000
        case .clear: return 1001
        case .explanation: return 1002
        case .localPremiumExplanation: return 1004
        case .exportReadState: return 1005
        case .importReadState: return 1006
        case .about: return 1003
        }
    }

    static func == (lhs: AyuGramFilterSettingsEntry, rhs: AyuGramFilterSettingsEntry) -> Bool {
        switch (lhs, rhs) {
        case let (.enabled(a), .enabled(b)), let (.chats(a), .chats(b)), let (.caseInsensitive(a), .caseInsensitive(b)), let (.automaticallyScheduleMessages(a), .automaticallyScheduleMessages(b)), let (.sendOnlinePackets(a), .sendOnlinePackets(b)), let (.sendReadPackets(a), .sendReadPackets(b)), let (.sendUploadProgress(a), .sendUploadProgress(b)), let (.sendOfflinePacketAfterOnline(a), .sendOfflinePacketAfterOnline(b)), let (.ghostMode(a), .ghostMode(b)), let (.showGhostToggleInDrawer(a), .showGhostToggleInDrawer(b)), let (.markReadAfterSend(a), .markReadAfterSend(b)), let (.hideSponsoredMessages(a), .hideSponsoredMessages(b)), let (.saveMessagesHistory(a), .saveMessagesHistory(b)), let (.saveForBots(a), .saveForBots(b)), let (.saveDeletedMessages(a), .saveDeletedMessages(b)), let (.saveFormatting(a), .saveFormatting(b)), let (.saveReactions(a), .saveReactions(b)), let (.saveMedia(a), .saveMedia(b)), let (.saveMediaInPrivateChats(a), .saveMediaInPrivateChats(b)), let (.saveMediaInPublicChannels(a), .saveMediaInPublicChannels(b)), let (.saveMediaInPrivateChannels(a), .saveMediaInPrivateChannels(b)), let (.saveMediaInPublicGroups(a), .saveMediaInPublicGroups(b)), let (.saveMediaInPrivateGroups(a), .saveMediaInPrivateGroups(b)), let (.localPremium(a), .localPremium(b)):
            return a == b
        case let (.editedMessageLabel(a), .editedMessageLabel(b)):
            return a == b
        case let (.deletedMessageMark(a), .deletedMessageMark(b)):
            return a == b
        case let (.pattern(ai, ap), .pattern(bi, bp)):
            return ai == bi && ap == bp
        case (.add, .add): return true
        case (.clear, .clear): return true
        case let (.explanation(a), .explanation(b)): return a == b
        case (.about, .about): return true
        case (.localPremiumExplanation, .localPremiumExplanation): return true
        case (.exportReadState, .exportReadState): return true
        case (.importReadState, .importReadState): return true
        case (.deletedHistory, .deletedHistory): return true
        default: return false
        }
    }

    static func < (lhs: AyuGramFilterSettingsEntry, rhs: AyuGramFilterSettingsEntry) -> Bool {
        lhs.stableId < rhs.stableId
    }

    func item(presentationData: ItemListPresentationData, arguments: Any) -> ListViewItem {
        let arguments = arguments as! AyuGramFilterSettingsArguments
        switch self {
        case let .enabled(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Enable message filters", "Включить фильтры сообщений"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.isEnabled = value }
            })
        case let .chats(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Filter messages in chats", "Фильтровать сообщения в чатах"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.filterChatMessages = value }
            })
        case let .caseInsensitive(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Case-insensitive matching", "Без учёта регистра"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.caseInsensitive = value }
            })
        case let .automaticallyScheduleMessages(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Automatically schedule messages", "Автоматически откладывать отправку сообщений"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update {
                    $0.automaticallyScheduleMessages = value
                    if value {
                        $0.markReadAfterSend = false
                    }
                }
            })
        case let .sendOnlinePackets(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Show online status", "Показывать статус «в сети»"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.sendOnlinePackets = value }
            })
        case let .sendReadPackets(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Send read receipts", "Отправлять статусы прочтения"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.sendReadPackets = value }
            })
        case let .sendUploadProgress(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Send typing status", "Отправлять статус набора текста"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.sendUploadProgress = value }
            })
        case let .sendOfflinePacketAfterOnline(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Offline-after-online Ghost Mode flag", "Флаг Ghost Mode «не в сети после подключения»"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.sendOfflinePacketAfterOnline = value }
            })
        case let .ghostMode(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Ghost Mode", "Режим Ghost Mode"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.setGhostMode(value) }
            })
        case let .showGhostToggleInDrawer(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Show Ghost Mode quick action (long-press Edit)", "Быстрый Ghost Mode при удержании «Изменить»"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.showGhostToggleInDrawer = value }
            })
        case let .markReadAfterSend(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Mark conversation as read after sending", "Отмечать переписку прочитанной после отправки"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update {
                    $0.markReadAfterSend = value
                    if value {
                        $0.automaticallyScheduleMessages = false
                    }
                }
            })
        case let .hideSponsoredMessages(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Hide sponsored messages in chats", "Скрывать рекламные сообщения в чатах"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.hideSponsoredMessages = value }
            })
        case let .saveMessagesHistory(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Save message text revisions", "Сохранять историю текста сообщений"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.saveMessagesHistory = value }
            })
        case let .saveForBots(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Save bot message revisions", "Сохранять историю сообщений ботов"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.saveForBots = value }
            })
        case let .saveDeletedMessages(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Save deleted message text", "Сохранять текст удалённых сообщений"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.saveDeletedMessages = value }
            })
        case .deletedHistory:
            return ItemListDisclosureItem(presentationData: presentationData, title: ayuGramFilterString("Saved deleted messages", "Архив удалённых сообщений"), label: "", sectionId: self.section, style: .blocks, disclosureStyle: .arrow, action: {
                arguments.showDeletedHistory()
            })
        case .exportReadState:
            return ItemListDisclosureItem(presentationData: presentationData, title: ayuGramFilterString("Export encrypted AyuSync snapshot", "Экспорт зашифрованного снимка AyuSync"), label: "", sectionId: self.section, style: .blocks, disclosureStyle: .arrow, action: {
                arguments.exportReadState()
            })
        case .importReadState:
            return ItemListDisclosureItem(presentationData: presentationData, title: ayuGramFilterString("Import encrypted AyuSync snapshot", "Импорт зашифрованного снимка AyuSync"), label: "", sectionId: self.section, style: .blocks, disclosureStyle: .arrow, action: {
                arguments.importReadState()
            })
        case let .saveFormatting(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Preserve text formatting in history", "Сохранять форматирование в истории"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.saveFormatting = value }
            })
        case let .saveReactions(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Save deleted-message reactions", "Сохранять реакции удалённых сообщений"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.saveReactions = value }
            })
        case let .saveMedia(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Save cached media in message history", "Сохранять загруженные медиафайлы в истории"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.saveMedia = value }
            })
        case let .saveMediaInPrivateChats(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Media in private chats", "Медиа из личных чатов"), value: value, sectionId: self.section, style: .blocks, updated: { value in arguments.update { $0.saveMediaInPrivateChats = value } })
        case let .saveMediaInPublicChannels(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Media in public channels", "Медиа из публичных каналов"), value: value, sectionId: self.section, style: .blocks, updated: { value in arguments.update { $0.saveMediaInPublicChannels = value } })
        case let .saveMediaInPrivateChannels(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Media in private channels", "Медиа из приватных каналов"), value: value, sectionId: self.section, style: .blocks, updated: { value in arguments.update { $0.saveMediaInPrivateChannels = value } })
        case let .saveMediaInPublicGroups(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Media in public groups", "Медиа из публичных групп"), value: value, sectionId: self.section, style: .blocks, updated: { value in arguments.update { $0.saveMediaInPublicGroups = value } })
        case let .saveMediaInPrivateGroups(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Media in private groups", "Медиа из приватных групп"), value: value, sectionId: self.section, style: .blocks, updated: { value in arguments.update { $0.saveMediaInPrivateGroups = value } })
        case let .localPremium(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Local Premium limits", "Локальные лимиты Premium"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.localPremium = value }
            })
        case let .pattern(index, pattern):
            return ItemListDisclosureItem(presentationData: presentationData, title: "\(ayuGramFilterString("Filter", "Фильтр")) \(index + 1)", label: pattern, sectionId: self.section, style: .blocks, disclosureStyle: .arrow, action: {
                arguments.editPattern(index)
            })
        case let .editedMessageLabel(value):
            return ItemListDisclosureItem(presentationData: presentationData, title: ayuGramFilterString("Edited message label", "Метка изменённого сообщения"), label: value.isEmpty ? ayuGramFilterString("Telegram default", "По умолчанию Telegram") : value, sectionId: self.section, style: .blocks, disclosureStyle: .arrow, action: {
                arguments.editEditedMessageLabel()
            })
        case let .deletedMessageMark(value):
            return ItemListDisclosureItem(presentationData: presentationData, title: ayuGramFilterString("Deleted message mark", "Метка удалённого сообщения"), label: value, sectionId: self.section, style: .blocks, disclosureStyle: .arrow, action: {
                arguments.editDeletedMessageMark()
            })
        case .add:
            return ItemListDisclosureItem(presentationData: presentationData, title: ayuGramFilterString("Add regular expression", "Добавить регулярное выражение"), label: "", sectionId: self.section, style: .blocks, disclosureStyle: .none, action: {
                arguments.editPattern(nil)
            })
        case .clear:
            return ItemListDisclosureItem(presentationData: presentationData, title: ayuGramFilterString("Clear all message filters", "Сбросить все фильтры сообщений"), label: "", sectionId: self.section, style: .blocks, disclosureStyle: .none, action: {
                arguments.clearFilters()
            })
        case let .explanation(text):
            return ItemListTextItem(presentationData: presentationData, text: .plain(text), sectionId: self.section)
        case .localPremiumExplanation:
            return ItemListTextItem(presentationData: presentationData, text: .plain(ayuGramFilterString("Local Premium changes interface limits on this device only. It does not grant Telegram Premium, billing benefits, or server authorization. Telegram may reject premium-only operations.", "Локальный Premium меняет только ограничения интерфейса на этом устройстве. Он не предоставляет Telegram Premium, платные преимущества или разрешение сервера. Telegram может отклонить операции, доступные только Premium.")), sectionId: self.section)
        case .about:
            return ItemListDisclosureItem(presentationData: presentationData, title: ayuGramFilterString("About AyuGram", "О AyuGram"), label: "", sectionId: self.section, style: .blocks, disclosureStyle: .arrow, action: {
                arguments.showAbout()
            })
        }
    }
}

private func ayuGramFilterSettingsEntries(_ configuration: AyuGramLocalFilterConfiguration) -> [AyuGramFilterSettingsEntry] {
    var entries: [AyuGramFilterSettingsEntry] = [
        .enabled(configuration.isEnabled),
        .chats(configuration.filterChatMessages),
        .caseInsensitive(configuration.caseInsensitive)
    ]
    entries.append(.editedMessageLabel(configuration.editedMessageLabel ?? ""))
    entries.append(.deletedMessageMark(configuration.deletedMessageMark))
    entries.append(.automaticallyScheduleMessages(configuration.automaticallyScheduleMessages))
    entries.append(.sendOnlinePackets(configuration.sendOnlinePackets))
    entries.append(.sendReadPackets(configuration.sendReadPackets))
    entries.append(.sendUploadProgress(configuration.sendUploadProgress))
    entries.append(.sendOfflinePacketAfterOnline(configuration.sendOfflinePacketAfterOnline))
    entries.append(.ghostMode(configuration.isGhostModeActive))
    entries.append(.showGhostToggleInDrawer(configuration.showGhostToggleInDrawer))
    entries.append(.markReadAfterSend(configuration.markReadAfterSend))
    entries.append(.hideSponsoredMessages(configuration.hideSponsoredMessages))
    entries.append(.saveMessagesHistory(configuration.saveMessagesHistory))
    entries.append(.saveForBots(configuration.saveForBots))
    entries.append(.saveDeletedMessages(configuration.saveDeletedMessages))
    entries.append(.deletedHistory)
    entries.append(.exportReadState)
    entries.append(.importReadState)
    entries.append(.saveFormatting(configuration.saveFormatting))
    entries.append(.saveReactions(configuration.saveReactions))
    entries.append(.saveMedia(configuration.saveMedia))
    entries.append(.saveMediaInPrivateChats(configuration.saveMediaInPrivateChats))
    entries.append(.saveMediaInPublicChannels(configuration.saveMediaInPublicChannels))
    entries.append(.saveMediaInPrivateChannels(configuration.saveMediaInPrivateChannels))
    entries.append(.saveMediaInPublicGroups(configuration.saveMediaInPublicGroups))
    entries.append(.saveMediaInPrivateGroups(configuration.saveMediaInPrivateGroups))
    entries.append(.localPremium(configuration.localPremium))
    for (index, pattern) in configuration.patterns.enumerated() {
        entries.append(.pattern(index, pattern))
    }
    if configuration.patterns.count < 32 {
        entries.append(.add)
    }
    if !configuration.patterns.isEmpty || configuration.isEnabled || configuration.filterChatMessages {
        entries.append(.clear)
    }
    entries.append(.explanation(ayuGramFilterString("These account-local settings control filtered messages, scheduled sending, online visibility, read receipts, typing indicators, sponsored-message visibility, and text revision history. History is local, limited to 20 text revisions per message and 30 days, and excludes Secret Chats, protected messages, and messages with TTL or ephemeral attributes. Hiding sponsored messages affects display on this device only. Paused read-state operations remain pending locally and resume when re-enabled. Read-state files are manually encrypted and transferred between your devices. Import updates local cloud-chat read states only when the imported snapshot has fewer unread messages. It does not send Telegram read receipts. Automatic scheduling sends ordinary messages through Telegram's scheduled queue after 11 seconds.", "Эти настройки аккаунта управляют фильтрами, отложенной отправкой, статусом в сети, отметками прочтения, индикатором набора текста, рекламой и историей текста сообщений. История хранится локально, ограничена 20 версиями на сообщение и 30 днями; Secret Chats, защищённые сообщения, TTL и ephemeral-сообщения исключены. Скрытие рекламы действует только на этом устройстве. Отложенные операции read-state хранятся локально и продолжаются после повторного включения. Файл синхронизации прочтения шифруется вручную и переносится между вашими устройствами. Импорт изменяет только локальные состояния облачных чатов, где в снимке меньше непрочитанных сообщений. Telegram не получает статусы прочтения. Обычные сообщения можно отправлять через очередь запланированных сообщений Telegram через 11 секунд.")))
    entries.append(.explanation(ayuGramFilterString("Manual AyuSync transfer includes encrypted cloud read state and text edit/deletion history. Cached media is not included.", "Ручной файл AyuSync содержит зашифрованные состояния прочтения облачных чатов и текстовую историю правок и удалений. Кэшированные медиафайлы не включаются.")))
    entries.append(.localPremiumExplanation)
    entries.append(.about)
    return entries
}

public func ayuGramFilterSettingsController(context: AccountContext) -> ViewController {
    let store = AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64())
    let initialState = AyuGramFilterSettingsState(configuration: store.load())
    let statePromise = ValuePromise(initialState, ignoreRepeated: true)
    let stateValue = Atomic(value: initialState)
    let updateState: ((AyuGramFilterSettingsState) -> AyuGramFilterSettingsState) -> Void = { f in
        statePromise.set(stateValue.modify(f))
    }

    var editPatternImpl: ((Int?) -> Void)?
    var editEditedMessageLabelImpl: (() -> Void)?
    var editDeletedMessageMarkImpl: (() -> Void)?
    var clearFiltersImpl: (() -> Void)?
    var showAboutImpl: (() -> Void)?
    var showDeletedHistoryImpl: (() -> Void)?
    var exportReadStateImpl: (() -> Void)?
    var importReadStateImpl: (() -> Void)?
    let arguments = AyuGramFilterSettingsArguments(update: { update in
        updateState { state in
            var state = state
            update(&state.configuration)
            _ = store.save(state.configuration)
            return state
        }
    }, editPattern: { index in
        editPatternImpl?(index)
    }, editEditedMessageLabel: {
        editEditedMessageLabelImpl?()
    }, editDeletedMessageMark: {
        editDeletedMessageMarkImpl?()
    }, clearFilters: {
        clearFiltersImpl?()
    }, showAbout: {
        showAboutImpl?()
    }, showDeletedHistory: {
        showDeletedHistoryImpl?()
    }, exportReadState: {
        exportReadStateImpl?()
    }, importReadState: {
        importReadStateImpl?()
    })

    let signal = combineLatest(context.sharedContext.presentationData, statePromise.get())
    |> deliverOnMainQueue
    |> map { presentationData, state -> (ItemListControllerState, (ItemListNodeState, Any)) in
        let controllerState = ItemListControllerState(presentationData: ItemListPresentationData(presentationData), title: .text("AyuGram"), leftNavigationButton: nil, rightNavigationButton: nil, backNavigationButton: ItemListBackButton(title: presentationData.strings.Common_Back), animateChanges: false)
        let listState = ItemListNodeState(presentationData: ItemListPresentationData(presentationData), entries: ayuGramFilterSettingsEntries(state.configuration), style: .blocks, animateChanges: true)
        return (controllerState, (listState, arguments))
    }
    let controller = ItemListController(context: context, state: signal)
    exportReadStateImpl = { [weak controller] in
        guard let controller else { return }
        let alert = UIAlertController(title: ayuGramFilterString("Export encrypted AyuSync snapshot", "Экспорт зашифрованного снимка AyuSync"), message: ayuGramFilterString("Choose a passphrase of at least 8 characters. Use the same passphrase when importing on your other device.", "Задайте пароль длиной не менее 8 символов. Используйте тот же пароль при импорте на другом устройстве."), preferredStyle: .alert)
        alert.addTextField { field in
            field.isSecureTextEntry = true
            field.placeholder = ayuGramFilterString("Passphrase", "Пароль")
        }
        alert.addAction(UIAlertAction(title: ayuGramFilterString("Cancel", "Отмена"), style: .cancel))
        alert.addAction(UIAlertAction(title: ayuGramFilterString("Export", "Экспорт"), style: .default, handler: { [weak controller] _ in
            guard let controller, let passphrase = alert.textFields?.first?.text else {
                return
            }
            guard passphrase.count >= 8 else {
                let failure = UIAlertController(title: ayuGramFilterString("Passphrase too short", "Пароль слишком короткий"), message: ayuGramFilterString("Use at least 8 characters.", "Используйте не менее 8 символов."), preferredStyle: .alert)
                failure.addAction(UIAlertAction(title: ayuGramFilterString("Close", "Закрыть"), style: .default))
                controller.present(failure, animated: true)
                return
            }
            let _ = ayuGramReadStateTransferSnapshot(context: context).start(next: { snapshot in
                do {
                    let data = try ayuGramSealReadStateTransfer(snapshot, passphrase: passphrase)
                    let fileName = "AyuGram-Snapshot-\(snapshot.createdAt).ayusync"
                    let fileURL = FileManager.default.temporaryDirectory.appendingPathComponent(fileName)
                    try data.write(to: fileURL, options: .atomic)
                    let shareController = UIActivityViewController(activityItems: [fileURL], applicationActivities: nil)
                    shareController.completionWithItemsHandler = { _, _, _, _ in
                        try? FileManager.default.removeItem(at: fileURL)
                    }
                    if let popover = shareController.popoverPresentationController {
                        popover.sourceView = controller.view
                        popover.sourceRect = CGRect(x: controller.view.bounds.midX, y: controller.view.bounds.midY, width: 1, height: 1)
                    }
                    controller.present(shareController, animated: true)
                } catch {
                    let failure = UIAlertController(title: ayuGramFilterString("Export failed", "Не удалось экспортировать"), message: error.localizedDescription, preferredStyle: .alert)
                    failure.addAction(UIAlertAction(title: ayuGramFilterString("Close", "Закрыть"), style: .default))
                    controller.present(failure, animated: true)
                }
            })
        }))
        controller.present(alert, animated: true)
    }
    importReadStateImpl = { [weak controller] in
        guard let controller else { return }
        let picker = UIDocumentPickerViewController(forOpeningContentTypes: [.data], asCopy: true)
        let pickerDelegate = AyuGramReadStateTransferPickerDelegate { [weak controller] url in
            guard let controller, let url else { return }
            let passwordAlert = UIAlertController(title: ayuGramFilterString("Import encrypted AyuSync snapshot", "Импорт зашифрованного снимка AyuSync"), message: ayuGramFilterString("Enter the passphrase used when exporting this file.", "Введите пароль, который использовался при экспорте файла."), preferredStyle: .alert)
            passwordAlert.addTextField { field in
                field.isSecureTextEntry = true
                field.placeholder = ayuGramFilterString("Passphrase", "Пароль")
            }
            passwordAlert.addAction(UIAlertAction(title: ayuGramFilterString("Cancel", "Отмена"), style: .cancel))
            passwordAlert.addAction(UIAlertAction(title: ayuGramFilterString("Continue", "Продолжить"), style: .default, handler: { [weak controller] _ in
                guard let controller, let passphrase = passwordAlert.textFields?.first?.text else { return }
                do {
                    let hasAccess = url.startAccessingSecurityScopedResource()
                    defer { if hasAccess { url.stopAccessingSecurityScopedResource() } }
                    let snapshot = try ayuGramOpenReadStateTransfer(Data(contentsOf: url), passphrase: passphrase)
                    guard snapshot.accountPeerId == context.account.peerId else {
                        throw NSError(domain: "AyuGramReadStateTransfer", code: 3)
                    }
                    let confirmation = UIAlertController(title: ayuGramFilterString("Import AyuSync history and read state locally?", "Импортировать историю и состояние прочтения AyuSync локально?"), message: ayuGramFilterString("Eligible text histories will be merged locally. Cloud chat read state only moves to fewer unread messages. No Telegram read receipts will be sent. Cached media is not included.", "Текстовая история будет объединена локально. Состояние прочтения облачных чатов изменится только в сторону меньшего числа непрочитанных. Telegram не получит статусы прочтения. Кэшированные медиафайлы не включаются."), preferredStyle: .alert)
                    confirmation.addAction(UIAlertAction(title: ayuGramFilterString("Cancel", "Отмена"), style: .cancel))
                    confirmation.addAction(UIAlertAction(title: ayuGramFilterString("Apply", "Применить"), style: .default, handler: { _ in
                        let _ = ayuGramApplyReadStateTransfer(snapshot, context: context).start(next: { updatedCount in
                            let message = updatedCount < 0
                                ? ayuGramFilterString("This file belongs to a different Telegram account.", "Файл относится к другому аккаунту Telegram.")
                                : ayuGramFilterString("AyuSync history and read state imported locally. No Telegram read receipts were sent.", "История и состояние прочтения AyuSync импортированы локально. Статусы прочтения не отправлялись.")
                            let result = UIAlertController(title: ayuGramFilterString("AyuSync import", "Импорт AyuSync"), message: message, preferredStyle: .alert)
                            result.addAction(UIAlertAction(title: ayuGramFilterString("Close", "Закрыть"), style: .default))
                            controller.present(result, animated: true)
                        })
                    }))
                    controller.present(confirmation, animated: true)
                } catch {
                    let failure = UIAlertController(title: ayuGramFilterString("Could not open AyuSync file", "Не удалось открыть файл AyuSync"), message: ayuGramFilterString("The passphrase may be wrong or the file may be invalid.", "Пароль может быть неверным или файл повреждён."), preferredStyle: .alert)
                    failure.addAction(UIAlertAction(title: ayuGramFilterString("Close", "Закрыть"), style: .default))
                    controller.present(failure, animated: true)
                }
            }))
            controller.present(passwordAlert, animated: true)
        }
        objc_setAssociatedObject(picker, &ayuGramReadStateTransferPickerKey, pickerDelegate, .OBJC_ASSOCIATION_RETAIN_NONATOMIC)
        picker.delegate = pickerDelegate
        controller.present(picker, animated: true)
    }
    clearFiltersImpl = { [weak controller] in
        guard let controller else { return }
        let confirmation = UIAlertController(title: ayuGramFilterString("Clear message filters?", "Сбросить фильтры сообщений?"), message: ayuGramFilterString("All regular-expression filters will be removed. Your edited-message label will be kept.", "Все регулярные выражения будут удалены. Метка изменённого сообщения сохранится."), preferredStyle: .alert)
        confirmation.addAction(UIAlertAction(title: ayuGramFilterString("Cancel", "Отмена"), style: .cancel))
        confirmation.addAction(UIAlertAction(title: ayuGramFilterString("Clear", "Сбросить"), style: .destructive, handler: { _ in
            var updated = stateValue.with { $0.configuration }
            updated.clearMessageFilters()
            _ = store.save(updated)
            updateState { _ in AyuGramFilterSettingsState(configuration: updated) }
        }))
        controller.present(confirmation, animated: true)
    }
    showAboutImpl = { [weak controller] in
        guard let controller else { return }
        let info = Bundle.main.infoDictionary ?? [:]
        let version = info["CFBundleShortVersionString"] as? String ?? "Unknown"
        let build = info["CFBundleVersion"] as? String ?? "Unknown"
        let message = ayuGramLocalizedString([
            "en": "Version \(version) (\(build))\n\nTelegram-iOS source\n\(ayuGramTelegramSourceSHA)\n\nAyuGram for Android reference\n\(ayuGramAndroidSourceSHA)\n\nCredits\nexteraGram · Telegraher · Cherrygram · Nagram · Telegram FOSS\n\nBased on Telegram-iOS, licensed under GPL-2.0-or-later.",
            "ru": "Версия \(version) (\(build))\n\nИсходный код Telegram-iOS\n\(ayuGramTelegramSourceSHA)\n\nИсходный код AyuGram для Android\n\(ayuGramAndroidSourceSHA)\n\nАвторы и проекты\nexteraGram · Telegraher · Cherrygram · Nagram · Telegram FOSS\n\nОсновано на Telegram-iOS, лицензия GPL-2.0-or-later.",
            "be": "Версія \(version) (\(build))\n\nЗыходны код Telegram-iOS\n\(ayuGramTelegramSourceSHA)\n\nЗыходны код AyuGram для Android\n\(ayuGramAndroidSourceSHA)\n\nАўтары і праекты\nexteraGram · Telegraher · Cherrygram · Nagram · Telegram FOSS\n\nНа аснове Telegram-iOS, ліцэнзія GPL-2.0-or-later.",
            "es": "Versión \(version) (\(build))\n\nCódigo fuente de Telegram-iOS\n\(ayuGramTelegramSourceSHA)\n\nReferencia de AyuGram para Android\n\(ayuGramAndroidSourceSHA)\n\nCréditos\nexteraGram · Telegraher · Cherrygram · Nagram · Telegram FOSS\n\nBasado en Telegram-iOS, con licencia GPL-2.0-or-later.",
            "pt": "Versão \(version) (\(build))\n\nCódigo-fonte do Telegram-iOS\n\(ayuGramTelegramSourceSHA)\n\nReferência do AyuGram para Android\n\(ayuGramAndroidSourceSHA)\n\nCréditos\nexteraGram · Telegraher · Cherrygram · Nagram · Telegram FOSS\n\nBaseado no Telegram-iOS, licenciado sob GPL-2.0-or-later.",
            "uk": "Версія \(version) (\(build))\n\nВихідний код Telegram-iOS\n\(ayuGramTelegramSourceSHA)\n\nДовідковий AyuGram для Android\n\(ayuGramAndroidSourceSHA)\n\nАвтори та проєкти\nexteraGram · Telegraher · Cherrygram · Nagram · Telegram FOSS\n\nНа основі Telegram-iOS, ліцензія GPL-2.0-or-later."
        ])
        let alert = UIAlertController(title: "AyuGram", message: message, preferredStyle: .alert)
        alert.addAction(UIAlertAction(title: ayuGramLocalizedString(["en": "Telegram source", "ru": "Исходный код Telegram", "be": "Зыходны код Telegram", "es": "Código fuente de Telegram", "pt": "Código-fonte do Telegram", "uk": "Вихідний код Telegram"]), style: .default, handler: { _ in
            if let url = URL(string: "https://github.com/TelegramMessenger/Telegram-iOS/commit/\(ayuGramTelegramSourceSHA)") {
                UIApplication.shared.open(url)
            }
        }))
        alert.addAction(UIAlertAction(title: ayuGramLocalizedString(["en": "AyuGram source", "ru": "Исходный код AyuGram", "be": "Зыходны код AyuGram", "es": "Código fuente de AyuGram", "pt": "Código-fonte do AyuGram", "uk": "Вихідний код AyuGram"]), style: .default, handler: { _ in
            if let url = URL(string: "https://github.com/AyuGram/AyuGram4A/commit/\(ayuGramAndroidSourceSHA)") {
                UIApplication.shared.open(url)
            }
        }))
        alert.addAction(UIAlertAction(title: ayuGramLocalizedString(["en": "AyuGram translations", "ru": "Переводы AyuGram", "be": "Пераклады AyuGram", "es": "Traducciones de AyuGram", "pt": "Traduções do AyuGram", "uk": "Переклади AyuGram"]), style: .default, handler: { _ in
            if let url = URL(string: "https://crowdin.com/project/ayugram") {
                UIApplication.shared.open(url)
            }
        }))
        alert.addAction(UIAlertAction(title: ayuGramLocalizedString(["en": "exteraGram translations", "ru": "Переводы exteraGram", "be": "Пераклады exteraGram", "es": "Traducciones de exteraGram", "pt": "Traduções do exteraGram", "uk": "Переклади exteraGram"]), style: .default, handler: { _ in
            if let url = URL(string: "https://crowdin.com/project/exteralocales") {
                UIApplication.shared.open(url)
            }
        }))
        alert.addAction(UIAlertAction(title: ayuGramLocalizedString(["en": "Close", "ru": "Закрыть", "be": "Закрыць", "es": "Cerrar", "pt": "Fechar", "uk": "Закрити"]), style: .cancel))
        controller.present(alert, animated: true)
    }
    showDeletedHistoryImpl = { [weak controller] in
        guard let controller else { return }
        ayuGramPruneArchivedMessageAttachments(accountPeerId: context.account.peerId.toInt64())
        let key = NoticeEntryKey(namespace: ValueBoxKey("ayugram.deletedText.v1"), key: ValueBoxKey("records"))
        let signal = context.account.postbox.transaction { transaction -> [AyuGramDisplayedDeletedMessage] in
            let cutoff = Int64(Date().timeIntervalSince1970) - 30 * 24 * 60 * 60
            let records = (transaction.getNoticeEntry(key: key)?.get([AyuGramDisplayedDeletedMessage].self) ?? []).filter { $0.savedAt >= cutoff }
            transaction.setNoticeEntry(key: key, value: CodableEntry(records))
            return records
        }
        |> deliverOnMainQueue
        let _ = signal.start(next: { [weak controller] records in
            guard !records.isEmpty else {
                let alert = UIAlertController(title: ayuGramFilterString("Saved deleted messages", "Архив удалённых сообщений"), message: ayuGramFilterString("No saved messages are available.", "Сохранённых сообщений нет."), preferredStyle: .alert)
                alert.addAction(UIAlertAction(title: ayuGramFilterString("Close", "Закрыть"), style: .default))
                controller?.present(alert, animated: true)
                return
            }
            let archiveController = AyuGramDeletedHistoryController(
                context: context,
                records: records,
                accountPeerId: context.account.peerId.toInt64(),
                deletedMark: stateValue.with { $0.configuration.deletedMessageMark },
                onClear: {
                    let _ = context.account.postbox.transaction { transaction in
                        transaction.setNoticeEntry(key: key, value: nil)
                    }.startStandalone()
                    ayuGramClearArchivedMessageAttachments(accountPeerId: context.account.peerId.toInt64())
                },
                sendArchivedText: { [weak controller] recordsToSend in
                    guard let controller else { return }
                    let recordsToSend = recordsToSend.filter { !$0.text.isEmpty || !ayuGramArchivedMessageAttachmentPaths(accountPeerId: context.account.peerId.toInt64(), messageId: $0.messageId).isEmpty }
                    guard !recordsToSend.isEmpty else { return }
                    let peerSelection = context.sharedContext.makePeerSelectionController(PeerSelectionControllerParams(context: context, filter: [.onlyWriteable, .excludeDisabled, .doNotSearchMessages], hasContactSelector: false, title: ayuGramFilterString("Send archived messages", "Отправить сообщения из архива"), selectForumThreads: true))
                    peerSelection.peerSelected = { [weak peerSelection] peer, threadId in
                        guard let peerSelection else { return }
                        peerSelection.dismiss()
                        let messages = ayuGramEnqueueArchivedMessages(records: recordsToSend.sorted(by: { $0.timestamp == $1.timestamp ? $0.messageId < $1.messageId : $0.timestamp < $1.timestamp }), accountPeerId: context.account.peerId.toInt64(), threadId: threadId)
                        guard !messages.isEmpty else { return }
                        let _ = enqueueMessages(account: context.account, peerId: peer.id, messages: messages).startStandalone()
                    }
                    controller.navigationController?.pushViewController(peerSelection, animated: true)
                }
            )
            let viewer = UINavigationController(rootViewController: archiveController)
            viewer.modalPresentationStyle = .pageSheet
            controller?.present(viewer, animated: true)
        })
    }
    editEditedMessageLabelImpl = { [weak controller] in
        guard let controller else { return }
        let current = stateValue.with { $0.configuration }
        let alert = UIAlertController(title: ayuGramFilterString("Edited message label", "Метка изменённого сообщения"), message: ayuGramFilterString("Leave empty to use Telegram's localized label. The value is stored only on this device for this account.", "Оставьте поле пустым, чтобы использовать подпись Telegram. Значение хранится только на этом устройстве отдельно для аккаунта."), preferredStyle: .alert)
        alert.addTextField { field in
            field.placeholder = ayuGramFilterString("Edited", "Изменено")
            field.text = current.editedMessageLabel
            field.autocapitalizationType = .sentences
            field.autocorrectionType = .default
        }
        alert.addAction(UIAlertAction(title: ayuGramFilterString("Cancel", "Отмена"), style: .cancel))
        alert.addAction(UIAlertAction(title: ayuGramFilterString("Save", "Сохранить"), style: .default, handler: { _ in
            let text = alert.textFields?.first?.text?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
            guard text.count <= 32 else {
                let errorAlert = UIAlertController(title: ayuGramFilterString("Label not saved", "Метка не сохранена"), message: ayuGramFilterString("The label must be 32 characters or fewer.", "Метка должна содержать не более 32 символов."), preferredStyle: .alert)
                errorAlert.addAction(UIAlertAction(title: "OK", style: .default))
                DispatchQueue.main.asyncAfter(deadline: .now() + 0.25) { controller.present(errorAlert, animated: true) }
                return
            }
            var updated = stateValue.with { $0.configuration }
            updated.editedMessageLabel = text.isEmpty ? nil : text
            _ = store.save(updated)
            updateState { _ in AyuGramFilterSettingsState(configuration: updated) }
        }))
        controller.present(alert, animated: true)
    }
    editDeletedMessageMarkImpl = { [weak controller] in
        guard let controller else { return }
        let current = stateValue.with { $0.configuration }
        let alert = UIAlertController(title: ayuGramFilterString("Deleted message mark", "Метка удалённого сообщения"), message: ayuGramFilterString("This local marker appears in the deleted-message archive. Leave empty to restore the default broom mark.", "Эта локальная метка отображается в архиве удалённых сообщений. Оставьте поле пустым, чтобы вернуть метку по умолчанию."), preferredStyle: .alert)
        alert.addTextField { field in
            field.placeholder = "🧹"
            field.text = current.deletedMessageMark
            field.autocapitalizationType = .none
            field.autocorrectionType = .no
        }
        alert.addAction(UIAlertAction(title: ayuGramFilterString("Cancel", "Отмена"), style: .cancel))
        alert.addAction(UIAlertAction(title: ayuGramFilterString("Save", "Сохранить"), style: .default, handler: { _ in
            let text = alert.textFields?.first?.text?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
            guard text.count <= 8, !text.contains("\n") else {
                let errorAlert = UIAlertController(title: ayuGramFilterString("Mark not saved", "Метка не сохранена"), message: ayuGramFilterString("Use up to 8 characters on one line.", "Используйте не более 8 символов в одну строку."), preferredStyle: .alert)
                errorAlert.addAction(UIAlertAction(title: "OK", style: .default))
                DispatchQueue.main.asyncAfter(deadline: .now() + 0.25) { controller.present(errorAlert, animated: true) }
                return
            }
            var updated = stateValue.with { $0.configuration }
            updated.deletedMessageMark = text.isEmpty ? "🧹" : text
            _ = store.save(updated)
            updateState { _ in AyuGramFilterSettingsState(configuration: updated) }
        }))
        controller.present(alert, animated: true)
    }
    editPatternImpl = { [weak controller] index in
        guard let controller else { return }
        let current = stateValue.with { $0.configuration }
        let alert = UIAlertController(title: index == nil ? ayuGramFilterString("Add filter", "Добавить фильтр") : ayuGramFilterString("Edit filter", "Изменить фильтр"), message: ayuGramFilterString("Enter a regular expression. Unsafe patterns are rejected.", "Введите регулярное выражение. Небезопасные шаблоны отклоняются."), preferredStyle: .alert)
        alert.addTextField { field in
            field.placeholder = ayuGramFilterString("Regular expression", "Регулярное выражение")
            if let index, current.patterns.indices.contains(index) {
                field.text = current.patterns[index]
            }
            field.autocapitalizationType = .none
            field.autocorrectionType = .no
        }
        alert.addAction(UIAlertAction(title: ayuGramFilterString("Cancel", "Отмена"), style: .cancel))
        alert.addAction(UIAlertAction(title: ayuGramFilterString("Save", "Сохранить"), style: .default, handler: { _ in
            guard let text = alert.textFields?.first?.text else { return }
            var updated = stateValue.with { $0.configuration }
            if let index, updated.patterns.indices.contains(index) {
                updated.patterns[index] = text
            } else if updated.patterns.count < 32 {
                updated.patterns.append(text)
            }
            do {
                _ = try AyuGramMessageFilter(configuration: updated)
                _ = store.save(updated)
                updateState { _ in AyuGramFilterSettingsState(configuration: updated) }
            } catch {
                let errorAlert = UIAlertController(title: ayuGramFilterString("Filter not saved", "Фильтр не сохранён"), message: ayuGramFilterString("This expression is invalid, empty, or outside the supported safe subset.", "Выражение пустое, некорректное или не входит в поддерживаемый безопасный набор."), preferredStyle: .alert)
                errorAlert.addAction(UIAlertAction(title: "OK", style: .default))
                DispatchQueue.main.asyncAfter(deadline: .now() + 0.25) {
                    controller.present(errorAlert, animated: true)
                }
            }
        }))
        if let index, current.patterns.indices.contains(index) {
            alert.addAction(UIAlertAction(title: ayuGramFilterString("Delete", "Удалить"), style: .destructive, handler: { _ in
                var updated = stateValue.with { $0.configuration }
                updated.patterns.remove(at: index)
                _ = store.save(updated)
                updateState { _ in AyuGramFilterSettingsState(configuration: updated) }
            }))
        }
        controller.present(alert, animated: true)
    }
    return controller
}
