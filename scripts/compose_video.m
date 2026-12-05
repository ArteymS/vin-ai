#import <AVFoundation/AVFoundation.h>
#import <CoreGraphics/CoreGraphics.h>
#import <CoreMedia/CoreMedia.h>
#import <CoreVideo/CoreVideo.h>
#import <Foundation/Foundation.h>
#import <ImageIO/ImageIO.h>

static CGImageRef LoadCGImageFromPath(NSString *path) {
    NSURL *url = [NSURL fileURLWithPath:path];
    CGImageSourceRef src = CGImageSourceCreateWithURL((__bridge CFURLRef)url, NULL);
    if (!src) return NULL;
    CGImageRef img = CGImageSourceCreateImageAtIndex(src, 0, NULL);
    CFRelease(src);
    return img;
}

static CVPixelBufferRef CreatePixelBufferWithCrossFade(
    CVPixelBufferPoolRef pool,
    CGImageRef prevImg,
    CGImageRef currImg,
    CGFloat alpha,
    NSInteger width,
    NSInteger height
) {
    CVPixelBufferRef pb = NULL;
    CVReturn status = kCVReturnError;
    if (pool) {
        status = CVPixelBufferPoolCreatePixelBuffer(kCFAllocatorDefault, pool, &pb);
    } else {
        NSDictionary *attrs = @{
            (NSString *)kCVPixelBufferCGImageCompatibilityKey: @YES,
            (NSString *)kCVPixelBufferCGBitmapContextCompatibilityKey: @YES,
        };
        status = CVPixelBufferCreate(
            kCFAllocatorDefault,
            (size_t)width,
            (size_t)height,
            kCVPixelFormatType_32ARGB,
            (__bridge CFDictionaryRef)attrs,
            &pb
        );
    }
    if (status != kCVReturnSuccess || !pb) return NULL;

    CVPixelBufferLockBaseAddress(pb, 0);
    void *data = CVPixelBufferGetBaseAddress(pb);
    size_t bytesPerRow = CVPixelBufferGetBytesPerRow(pb);
    CGColorSpaceRef cs = CGColorSpaceCreateDeviceRGB();
    CGContextRef ctx = CGBitmapContextCreate(
        data,
        (size_t)width,
        (size_t)height,
        8,
        bytesPerRow,
        cs,
        kCGImageAlphaNoneSkipFirst
    );
    CGColorSpaceRelease(cs);

    if (ctx) {
        CGRect rect = CGRectMake(0, 0, (CGFloat)width, (CGFloat)height);
        CGContextSetRGBFillColor(ctx, 10.0 / 255.0, 17.0 / 255.0, 32.0 / 255.0, 1.0);
        CGContextFillRect(ctx, rect);
        if (prevImg && alpha < 0.999) {
            CGContextSetAlpha(ctx, 1.0);
            CGContextDrawImage(ctx, rect, prevImg);
        }
        if (currImg) {
            CGContextSetAlpha(ctx, alpha);
            CGContextDrawImage(ctx, rect, currImg);
        }
        CGContextRelease(ctx);
    }
    CVPixelBufferUnlockBaseAddress(pb, 0);
    return pb;
}

int main(int argc, const char *argv[]) {
    @autoreleasepool {
        if (argc < 2) {
            fprintf(stderr, "Usage: compose_video <manifest.json>\n");
            return 2;
        }
        NSString *manifestPath = [NSString stringWithUTF8String:argv[1]];
        NSData *manifestData = [NSData dataWithContentsOfFile:manifestPath];
        if (!manifestData) {
            fprintf(stderr, "Failed to read manifest\n");
            return 2;
        }
        NSError *jsonErr = nil;
        NSDictionary *manifest = [NSJSONSerialization JSONObjectWithData:manifestData options:0 error:&jsonErr];
        if (!manifest) {
            fprintf(stderr, "Manifest parse error: %s\n", [[jsonErr localizedDescription] UTF8String]);
            return 2;
        }

        NSInteger width = [manifest[@"width"] integerValue];
        NSInteger height = [manifest[@"height"] integerValue];
        int32_t fps = (int32_t)[manifest[@"fps"] integerValue];
        NSString *outputMp4 = manifest[@"output_mp4"];
        NSArray<NSDictionary *> *scenes = manifest[@"scenes"];

        NSFileManager *fm = [NSFileManager defaultManager];
        NSString *tempVideoPath = [NSTemporaryDirectory() stringByAppendingPathComponent:
            [NSString stringWithFormat:@"vinai_silent_%@.mp4", [[NSUUID UUID] UUIDString]]];
        [fm removeItemAtPath:tempVideoPath error:nil];
        [fm removeItemAtPath:outputMp4 error:nil];

        NSError *writerErr = nil;
        AVAssetWriter *writer = [AVAssetWriter assetWriterWithURL:[NSURL fileURLWithPath:tempVideoPath]
                                                         fileType:AVFileTypeMPEG4
                                                            error:&writerErr];
        if (!writer) {
            fprintf(stderr, "AVAssetWriter init error: %s\n", [[writerErr localizedDescription] UTF8String]);
            return 1;
        }

        NSDictionary *videoSettings = @{
            AVVideoCodecKey: AVVideoCodecTypeH264,
            AVVideoWidthKey: @(width),
            AVVideoHeightKey: @(height),
            AVVideoCompressionPropertiesKey: @{
                AVVideoAverageBitRateKey: @(4500000),
                AVVideoProfileLevelKey: AVVideoProfileLevelH264HighAutoLevel,
            },
        };
        AVAssetWriterInput *vInput = [AVAssetWriterInput assetWriterInputWithMediaType:AVMediaTypeVideo
                                                                        outputSettings:videoSettings];
        vInput.expectsMediaDataInRealTime = NO;

        NSDictionary *pbAttrs = @{
            (NSString *)kCVPixelBufferPixelFormatTypeKey: @(kCVPixelFormatType_32ARGB),
            (NSString *)kCVPixelBufferWidthKey: @(width),
            (NSString *)kCVPixelBufferHeightKey: @(height),
        };
        AVAssetWriterInputPixelBufferAdaptor *adaptor =
            [AVAssetWriterInputPixelBufferAdaptor assetWriterInputPixelBufferAdaptorWithAssetWriterInput:vInput
                                                                             sourcePixelBufferAttributes:pbAttrs];
        [writer addInput:vInput];
        [writer startWriting];
        [writer startSessionAtSourceTime:kCMTimeZero];

        int64_t frameIndex = 0;
        CGImageRef prevImg = NULL;
        const NSInteger fadeFrames = 10;

        for (NSUInteger sIdx = 0; sIdx < scenes.count; sIdx++) {
            NSDictionary *sc = scenes[sIdx];
            NSString *imgPath = sc[@"image"];
            double durSec = [sc[@"duration_sec"] doubleValue];
            NSInteger totalFrames = MAX(1, (NSInteger)llround(durSec * (double)fps));

            CGImageRef currImg = LoadCGImageFromPath(imgPath);
            if (!currImg) {
                fprintf(stderr, "Failed to load image: %s\n", [imgPath UTF8String]);
                if (prevImg) CGImageRelease(prevImg);
                return 1;
            }

            CVPixelBufferRef staticPb = CreatePixelBufferWithCrossFade(
                adaptor.pixelBufferPool, NULL, currImg, 1.0, width, height);
            if (!staticPb) {
                fprintf(stderr, "Failed to create static pixel buffer\n");
                CGImageRelease(currImg);
                if (prevImg) CGImageRelease(prevImg);
                return 1;
            }

            NSInteger activeFade = (prevImg != NULL && totalFrames > fadeFrames) ? fadeFrames : 0;
            for (NSInteger f = 0; f < totalFrames; f++) {
                while (!vInput.isReadyForMoreMediaData) {
                    [NSThread sleepForTimeInterval:0.004];
                }
                CMTime pts = CMTimeMake(frameIndex, fps);
                if (f < activeFade) {
                    CGFloat alpha = (CGFloat)(f + 1) / (CGFloat)activeFade;
                    CVPixelBufferRef fadePb = CreatePixelBufferWithCrossFade(
                        adaptor.pixelBufferPool, prevImg, currImg, alpha, width, height);
                    if (fadePb) {
                        [adaptor appendPixelBuffer:fadePb withPresentationTime:pts];
                        CVPixelBufferRelease(fadePb);
                    }
                } else {
                    [adaptor appendPixelBuffer:staticPb withPresentationTime:pts];
                }
                frameIndex++;
            }

            CVPixelBufferRelease(staticPb);
            if (prevImg) CGImageRelease(prevImg);
            prevImg = currImg;
        }
        if (prevImg) CGImageRelease(prevImg);

        [vInput markAsFinished];
        dispatch_semaphore_t writeSem = dispatch_semaphore_create(0);
        [writer finishWritingWithCompletionHandler:^{
            dispatch_semaphore_signal(writeSem);
        }];
        dispatch_semaphore_wait(writeSem, DISPATCH_TIME_FOREVER);

        if (writer.status != AVAssetWriterStatusCompleted) {
            fprintf(stderr, "Writer failed: %s\n", [[writer.error localizedDescription] UTF8String]);
            return 1;
        }

        // Compose H.264 video with timed Russian narration audio tracks
        AVMutableComposition *composition = [AVMutableComposition composition];
        AVURLAsset *videoAsset = [AVURLAsset URLAssetWithURL:[NSURL fileURLWithPath:tempVideoPath] options:nil];
        AVAssetTrack *srcVideoTrack = [[videoAsset tracksWithMediaType:AVMediaTypeVideo] firstObject];
        if (!srcVideoTrack) {
            fprintf(stderr, "Missing video track in temp video\n");
            return 1;
        }
        AVMutableCompositionTrack *dstVideoTrack =
            [composition addMutableTrackWithMediaType:AVMediaTypeVideo preferredTrackID:kCMPersistentTrackID_Invalid];
        NSError *insErr = nil;
        [dstVideoTrack insertTimeRange:CMTimeRangeMake(kCMTimeZero, videoAsset.duration)
                               ofTrack:srcVideoTrack
                                atTime:kCMTimeZero
                                 error:&insErr];

        AVMutableCompositionTrack *dstAudioTrack =
            [composition addMutableTrackWithMediaType:AVMediaTypeAudio preferredTrackID:kCMPersistentTrackID_Invalid];
        double cursorSec = 0.0;
        for (NSDictionary *sc in scenes) {
            NSString *audioPath = sc[@"audio"];
            double durSec = [sc[@"duration_sec"] doubleValue];
            if (audioPath && [fm fileExistsAtPath:audioPath]) {
                AVURLAsset *aAsset = [AVURLAsset URLAssetWithURL:[NSURL fileURLWithPath:audioPath] options:nil];
                AVAssetTrack *srcAudioTrack = [[aAsset tracksWithMediaType:AVMediaTypeAudio] firstObject];
                if (srcAudioTrack && dstAudioTrack) {
                    CMTime insertAt = CMTimeMakeWithSeconds(cursorSec + 0.15, 600);
                    CMTime maxDur = CMTimeMakeWithSeconds(MAX(0.1, durSec - 0.2), 600);
                    CMTime sliceDur = CMTimeMinimum(aAsset.duration, maxDur);
                    [dstAudioTrack insertTimeRange:CMTimeRangeMake(kCMTimeZero, sliceDur)
                                           ofTrack:srcAudioTrack
                                            atTime:insertAt
                                             error:nil];
                }
            }
            cursorSec += durSec;
        }

        AVAssetExportSession *exporter =
            [AVAssetExportSession exportSessionWithAsset:composition presetName:AVAssetExportPreset1920x1080];
        if (!exporter) {
            fprintf(stderr, "Failed to create AVAssetExportSession\n");
            return 1;
        }
        exporter.outputURL = [NSURL fileURLWithPath:outputMp4];
        exporter.outputFileType = AVFileTypeMPEG4;
        exporter.shouldOptimizeForNetworkUse = YES;

        dispatch_semaphore_t expSem = dispatch_semaphore_create(0);
        [exporter exportAsynchronouslyWithCompletionHandler:^{
            dispatch_semaphore_signal(expSem);
        }];
        dispatch_semaphore_wait(expSem, DISPATCH_TIME_FOREVER);

        [fm removeItemAtPath:tempVideoPath error:nil];

        if (exporter.status != AVAssetExportSessionStatusCompleted) {
            fprintf(stderr, "Export failed: %s\n", [[exporter.error localizedDescription] UTF8String]);
            return 1;
        }

        AVURLAsset *finalAsset = [AVURLAsset URLAssetWithURL:[NSURL fileURLWithPath:outputMp4] options:nil];
        double totalSec = CMTimeGetSeconds(finalAsset.duration);
        NSUInteger vCount = [finalAsset tracksWithMediaType:AVMediaTypeVideo].count;
        NSUInteger aCount = [finalAsset tracksWithMediaType:AVMediaTypeAudio].count;
        printf("EXPORT_OK duration=%.1fs videoTracks=%lu audioTracks=%lu\n",
               totalSec, (unsigned long)vCount, (unsigned long)aCount);
        if (vCount < 1 || aCount < 1) {
            return 1;
        }
    }
    return 0;
}
