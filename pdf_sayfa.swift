import AppKit
import Foundation
import PDFKit

func fail(_ message: String) -> Never {
    FileHandle.standardError.write(Data((message + "\n").utf8))
    exit(1)
}

let args = CommandLine.arguments
guard args.count == 3 || args.count == 4 else {
    fail("PDF işlemi veya dosya yolu eksik.")
}

let url = URL(fileURLWithPath: args[2])
guard let document = PDFDocument(url: url) else {
    fail("PDF açılamadı.")
}
guard !document.isLocked else {
    fail("PDF şifreli. Sunumu şifresiz olarak dışa aktar.")
}
guard document.pageCount > 0 else {
    fail("PDF'de gösterilecek sayfa yok.")
}

if args[1] == "count" {
    print(document.pageCount)
} else if args[1] == "render", args.count == 4, let index = Int(args[3]),
          (0 ..< document.pageCount).contains(index), let page = document.page(at: index) {
    let size = page.bounds(for: .cropBox).size
    guard size.width.isFinite, size.height.isFinite, size.width > 0, size.height > 0 else {
        fail("PDF sayfasının boyutu geçersiz.")
    }

    let scale = min(1200 / size.width, 850 / size.height)
    let targetSize = NSSize(width: max(1, (size.width * scale).rounded()),
                            height: max(1, (size.height * scale).rounded()))
    let image = page.thumbnail(of: targetSize, for: .cropBox)
    var rect = CGRect(origin: .zero, size: image.size)
    guard let raster = image.cgImage(forProposedRect: &rect, context: nil, hints: nil),
          let png = NSBitmapImageRep(cgImage: raster).representation(using: .png, properties: [:]) else {
        fail("PDF sayfası görüntüye dönüştürülemedi.")
    }

    FileHandle.standardOutput.write(png)
} else {
    fail("Geçersiz PDF sayfası.")
}
