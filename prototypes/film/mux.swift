// Put an audio track on a video, keeping the video as it is (cut to the shorter of the two):
//     swift prototypes/film/mux.swift <video.mp4> <audio.m4a> <out.mp4>
import AVFoundation

let a = CommandLine.arguments
let video = AVURLAsset(url: URL(fileURLWithPath: a[1])), audio = AVURLAsset(url: URL(fileURLWithPath: a[2]))
let out = URL(fileURLWithPath: a[3])
let comp = AVMutableComposition()
let done = DispatchSemaphore(value: 0)
Task {
    let vTrack = try await video.loadTracks(withMediaType: .video)[0]
    let aTrack = try await audio.loadTracks(withMediaType: .audio)[0]
    let length = try await video.load(.duration)
    let range = CMTimeRange(start: .zero, duration: length)
    try comp.addMutableTrack(withMediaType: .video, preferredTrackID: kCMPersistentTrackID_Invalid)!.insertTimeRange(range, of: vTrack, at: .zero)
    let audioLength = try await audio.load(.duration)
    try comp.addMutableTrack(withMediaType: .audio, preferredTrackID: kCMPersistentTrackID_Invalid)!.insertTimeRange(CMTimeRange(start: .zero, duration: CMTimeMinimum(length, audioLength)), of: aTrack, at: .zero)
    try? FileManager.default.removeItem(at: out)
    let export = AVAssetExportSession(asset: comp, presetName: AVAssetExportPresetPassthrough)!
    export.outputURL = out
    export.outputFileType = .mp4
    await export.export()
    print("wrote \(out.path): status \(export.status.rawValue) \(export.error?.localizedDescription ?? "")")
    done.signal()
}
done.wait()
