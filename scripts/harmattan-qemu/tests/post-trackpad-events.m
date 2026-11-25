/* SPDX-License-Identifier: GPL-2.0-or-later
 * Explicit, synthetic AppKit integration probe. This is not physical input.
 * Build: clang -framework Cocoa post-trackpad-events.m -o post-trackpad-events
 */
#import <Cocoa/Cocoa.h>
#include <errno.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static double number(const char *text)
{
    char *end;
    errno = 0;
    double value = strtod(text, &end);
    if (errno || end == text || *end || !isfinite(value)) {
        fprintf(stderr, "Invalid number\n"); exit(2);
    }
    return value;
}

static void require_target(pid_t pid, CGPoint point)
{
    BOOL target = [NSWorkspace sharedWorkspace].frontmostApplication.processIdentifier == pid;
    BOOL ownsPoint = NO;
    CFArrayRef windows = CGWindowListCopyWindowInfo(
        kCGWindowListOptionOnScreenOnly | kCGWindowListExcludeDesktopElements, kCGNullWindowID);
    for (NSDictionary *window in (NSArray *)windows) {
        CGRect bounds;
        if ([window[(id)kCGWindowLayer] integerValue] != kCGNormalWindowLevel ||
            [window[(id)kCGWindowAlpha] doubleValue] <= 0 ||
            !CGRectMakeWithDictionaryRepresentation((CFDictionaryRef)window[(id)kCGWindowBounds], &bounds) ||
            !CGRectContainsPoint(bounds, point)) continue;
        ownsPoint = [window[(id)kCGWindowOwnerPID] intValue] == pid;
        break;
    }
    if (windows) CFRelease(windows);
    if (!target || !ownsPoint) {
        fprintf(stderr, "Target lost foreground or no longer owns the event location; stopped\n");
        exit(1);
    }
}

static void post(pid_t pid, CGPoint point, int phase, int momentum, double dx, double dy)
{
    require_target(pid, point);
    CGEventRef event = CGEventCreateScrollWheelEvent(NULL, kCGScrollEventUnitPixel, 2, 0, 0);
    CGEventSetLocation(event, point);
    CGEventSetIntegerValueField(event, kCGScrollWheelEventIsContinuous, 1);
    CGEventSetIntegerValueField(event, kCGScrollWheelEventScrollPhase, phase);
    CGEventSetIntegerValueField(event, kCGScrollWheelEventMomentumPhase, momentum);
    CGEventSetDoubleValueField(event, kCGScrollWheelEventPointDeltaAxis1, dy);
    CGEventSetDoubleValueField(event, kCGScrollWheelEventPointDeltaAxis2, dx);
    CGEventSetDoubleValueField(event, kCGScrollWheelEventFixedPtDeltaAxis1, dy);
    CGEventSetDoubleValueField(event, kCGScrollWheelEventFixedPtDeltaAxis2, dx);
    /* Let WindowServer assign the scroll event's window. Direct PID posting
     * can arrive without the window association required by AppKit hit tests. */
    CGEventPost(kCGHIDEventTap, event);
    CFRelease(event);
}

int main(int argc, const char **argv)
{
    @autoreleasepool {
        if (argc != 9) {
            fprintf(stderr, "Usage: post-trackpad-events PID SCREEN_X SCREEN_Y DX DY STEPS INTERVAL_MS end|cancel|momentum|hold\n");
            return 2;
        }
        double process = number(argv[1]), stepsValue = number(argv[6]), interval = number(argv[7]);
        if (process <= 0 || process > INT_MAX || process != floor(process) ||
            stepsValue < 1 || stepsValue > 300 || stepsValue != floor(stepsValue) || interval < 5 || interval > 100) return 2;
        pid_t pid = (pid_t)process;
        const char *ending = argv[8];
        if (strcmp(ending, "end") && strcmp(ending, "cancel") && strcmp(ending, "momentum") && strcmp(ending, "hold")) return 2;
        NSRunningApplication *app = [NSRunningApplication runningApplicationWithProcessIdentifier:pid];
        if (!app || ![[app bundleIdentifier] isEqualToString:@"org.harmattan.qemu.n9"]) {
            fprintf(stderr, "Target must be the explicitly selected Harmattan N9 process\n"); return 2;
        }
        if (!CGPreflightPostEventAccess()) {
            fprintf(stderr, "Event-posting access is unavailable; no events sent\n"); return 1;
        }
        CGPoint point = CGPointMake(number(argv[2]), number(argv[3]));
        double dx = number(argv[4]), dy = number(argv[5]);
        if (fabs(dx) > 100 || fabs(dy) > 100) return 2;
        [app activateWithOptions:0];
        usleep(250000);
        require_target(pid, point);
        CGEventRef move = CGEventCreateMouseEvent(NULL, kCGEventMouseMoved, point, kCGMouseButtonLeft);
        CGEventPost(kCGHIDEventTap, move);
        CFRelease(move);
        usleep(50000);
        for (int i = 0; i < (int)stepsValue; ++i) {
            post(pid, point, i ? kCGScrollPhaseChanged : kCGScrollPhaseBegan, 0, dx, dy);
            usleep((useconds_t)(interval * 1000));
        }
        if (strcmp(ending, "hold")) post(pid, point,
            !strcmp(ending, "cancel") ? kCGScrollPhaseCancelled : kCGScrollPhaseEnded, 0, 0, 0);
        printf("Synthetic direct phase %s at %.6f\n", ending, [[NSProcessInfo processInfo] systemUptime]);
        fflush(stdout);
        if (!strcmp(ending, "momentum")) {
            for (int i = 0; i < 8; ++i) {
                post(pid, point, 0, i ? kCGMomentumScrollPhaseContinue : kCGMomentumScrollPhaseBegin, dx, dy);
                usleep((useconds_t)(interval * 1000));
            }
            post(pid, point, 0, kCGMomentumScrollPhaseEnd, 0, 0);
        }
    }
    return 0;
}
