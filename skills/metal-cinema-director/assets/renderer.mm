#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>

// Stream RGBA to the encoder, diagnostics to stderr. No per-frame files.
int main(int argc, char **argv) {
  @autoreleasepool {
    if (argc != 6)
      return 2;
    const int width = atoi(argv[2]), height = atoi(argv[3]),
              frames = atoi(argv[4]);
    const int look = atoi(argv[5]);
    if (width < 1 || width > 3840 || height < 1 || height > 2160 ||
        frames < 1 || frames > 3600 || look < 0 || look > 2)
      return 2;
    auto device = MTLCreateSystemDefaultDevice();
    if (!device) {
      fprintf(stderr, "No Metal device available.\n");
      return 3;
    }
    NSError *error = nil;
    NSString *src = [NSString
        stringWithContentsOfFile:[NSString stringWithUTF8String:argv[1]]
                        encoding:NSUTF8StringEncoding
                           error:&error];
    if (!src) {
      NSLog(@"%@", error);
      return 4;
    }
    auto library = [device newLibraryWithSource:src options:nil error:&error];
    if (!library) {
      NSLog(@"%@", error);
      return 5;
    }
    auto kernel = [library newFunctionWithName:@"draw"];
    if (!kernel)
      return 6;
    auto pipe = [device newComputePipelineStateWithFunction:kernel
                                                      error:&error];
    if (!pipe) {
      NSLog(@"%@", error);
      return 6;
    }
    auto queue = [device newCommandQueue];
    size_t n = (size_t)width * height * 4;
    auto buffer = [device newBufferWithLength:n
                                      options:MTLResourceStorageModeShared];
    if (!buffer || !queue)
      return 7;
    double gpu = 0;
    for (int i = 0; i < frames; ++i) {
      @autoreleasepool {
        float position;
        if (scanf("%f", &position) != 1 || !std::isfinite(position) ||
            position < 0 || position > 1)
          return 8;
        auto cmd = [queue commandBuffer];
        auto enc = [cmd computeCommandEncoder];
        [enc setComputePipelineState:pipe];
        float params[4] = {float(width), float(height), float(i) / frames,
                           position};
        [enc setBuffer:buffer offset:0 atIndex:0];
        [enc setBytes:params length:sizeof(params) atIndex:1];
        [enc setBytes:&look length:sizeof(look) atIndex:2];
        [enc dispatchThreads:MTLSizeMake(width, height, 1)
            threadsPerThreadgroup:MTLSizeMake(16, 16, 1)];
        [enc endEncoding];
        [cmd commit];
        [cmd waitUntilCompleted];
        if (cmd.status != MTLCommandBufferStatusCompleted) {
          NSLog(@"%@", cmd.error);
          return 9;
        }
        gpu += cmd.GPUEndTime - cmd.GPUStartTime;
        if (fwrite(buffer.contents, 1, n, stdout) != n)
          return 10;
      }
    }
    if (fflush(stdout) == EOF)
      return 10;
    fprintf(stderr, "Metal GPU %.3f s, %d frames\n", gpu, frames);
    return 0;
  }
}
