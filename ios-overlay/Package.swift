// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "AyuGramFilterModel",
    products: [
        .library(name: "AyuGramFilterModel", targets: ["AyuGramFilterModel"])
    ],
    targets: [
        .target(name: "AyuGramFilterModel", path: "Sources"),
        .testTarget(name: "AyuGramFilterModelTests", dependencies: ["AyuGramFilterModel"], path: "Tests")
    ]
)
