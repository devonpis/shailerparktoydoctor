// seg W H < rgb24 frames > gray masks : macOS foreground subject mask for each frame
import Foundation
import Vision
import CoreVideo
import CoreImage
let W=Int(CommandLine.arguments[1])!, H=Int(CommandLine.arguments[2])!
let inp=FileHandle.standardInput, out=FileHandle.standardOutput
let cs=CGColorSpaceCreateDeviceRGB()
while true {
  var d=Data(); while d.count<W*H*4 { let c=inp.readData(ofLength:W*H*4-d.count); if c.isEmpty {break}; d.append(c) }
  if d.count<W*H*4 {break}
  autoreleasepool {
    let p=CGDataProvider(data:d as CFData)!
    let img=CGImage(width:W,height:H,bitsPerComponent:8,bitsPerPixel:32,bytesPerRow:W*4,space:cs,bitmapInfo:CGBitmapInfo(rawValue:CGImageAlphaInfo.noneSkipLast.rawValue),provider:p,decode:nil,shouldInterpolate:false,intent:.defaultIntent)!
    let r=VNGenerateForegroundInstanceMaskRequest(); let h=VNImageRequestHandler(cgImage:img)
    var o=[UInt8](repeating:0,count:W*H)
    do { try h.perform([r])
      if let q=r.results?.first {
        let b=try q.generateScaledMaskForImage(forInstances:q.allInstances,from:h)
        CVPixelBufferLockBaseAddress(b,.readOnly)
        let w=CVPixelBufferGetWidth(b),hh=CVPixelBufferGetHeight(b),s=CVPixelBufferGetBytesPerRow(b)/4
        let f=CVPixelBufferGetBaseAddress(b)!.assumingMemoryBound(to:Float32.self)
        if w==W && hh==H { for y in 0..<H { for x in 0..<W { o[y*W+x]=UInt8(max(0,min(255,f[y*s+x]*255))) } } }
        CVPixelBufferUnlockBaseAddress(b,.readOnly)
      } } catch { FileHandle.standardError.write("\(error)\n".data(using:.utf8)!) }
    out.write(Data(o))
  }
}
