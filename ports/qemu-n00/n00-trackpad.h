/* SPDX-License-Identifier: GPL-2.0-or-later
 * Translate AppKit's direct scrolling phase into one guest touch. The guest
 * owns gesture recognition and inertia; host momentum must not drag it again.
 * Design reference and validation scope: docs/trackpad.md.
 */
#import <Cocoa/Cocoa.h>
#include <fcntl.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

@protocol N00TrackpadTarget
- (void)n00TrackpadMouseEvent:(NSEvent *)event;
@end

@interface N00Trackpad : NSObject
{
    NSView<N00TrackpadTarget> *target; /* owned by the caller, not retained */
    NSWindow *gestureWindow; /* target's window for the captured sequence */
    NSRect viewport, guestBounds;
    NSPoint point, lastGuestPoint;
    BOOL tracking, pressed, suppressTail, ready, disabled;
    FILE *traceFile;
    NSString *readyPath;
    NSInteger sequence;
}
- (id)initWithView:(NSView<N00TrackpadTarget> *)view;
- (BOOL)handleEvent:(NSEvent *)event enabled:(BOOL)enabled buttons:(NSUInteger)buttons;
- (void)cancel;
@end

@implementation N00Trackpad
- (id)initWithView:(NSView<N00TrackpadTarget> *)view
{
    self = [super init];
    if (self) {
        target = view;
        const char *path = getenv("N00_COCOA_TRACKPAD_READY");
        readyPath = path ? [[NSString alloc] initWithUTF8String:path] : nil;
        const char *mode = getenv("N00_COCOA_TRACKPAD");
        disabled = mode && !strcmp(mode, "off");
        const char *tracePath = getenv("N00_COCOA_TRACKPAD_TRACE");
        if (tracePath) {
            int fd = open(tracePath, O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW, 0600);
            if (fd >= 0) {
                traceFile = fdopen(fd, "w");
                if (!traceFile) close(fd);
            }
            if (!traceFile) fprintf(stderr, "N00_TRACKPAD_TRACE_OPEN_FAILED\n");
        }
    }
    return self;
}

- (void)dealloc
{
    [readyPath release];
    if (traceFile) fclose(traceFile);
    [super dealloc];
}

- (BOOL)isReady
{
    if (!readyPath || ready) return YES;
    int fd = open([readyPath fileSystemRepresentation], O_RDONLY | O_NOFOLLOW | O_NONBLOCK);
    if (fd < 0) return NO;
    char value[7];
    ssize_t size = read(fd, value, sizeof(value));
    close(fd);
    ready = size == 6 && !memcmp(value, "ready\n", 6);
    return ready;
}

- (NSRect)displayRect
{
    if ([target isHiddenOrHasHiddenAncestor]) return NSZeroRect;
    return [target convertRect:NSIntersectionRect([target bounds], [target visibleRect]) toView:nil];
}

- (BOOL)hit:(NSEvent *)event
{
    NSWindow *window = [target window];
    if (!window || [event window] != window || ![window isKeyWindow]) return NO;
    NSView *content = [window contentView];
    NSPoint location = [event locationInWindow];
    if ([content superview]) location = [[content superview] convertPoint:location fromView:nil];
    /* The existing skin hit test includes the glass edges, but excludes the
     * side key, window frame and boot overlay. Do not broaden that input area. */
    return [content hitTest:location] == target;
}

- (NSPoint)clamp:(NSPoint)value
{
    return NSMakePoint(fmin(NSMaxX(viewport), fmax(NSMinX(viewport), value.x)),
                       fmin(NSMaxY(viewport), fmax(NSMinY(viewport), value.y)));
}

- (void)send:(NSEventType)type at:(NSTimeInterval)time
{
    if (type == NSEventTypeLeftMouseUp) {
        /* A resize may already have changed the view transform. Release at
         * the last delivered guest point, rather than moving on cancellation. */
        point = [target convertPoint:lastGuestPoint toView:nil];
    } else {
        lastGuestPoint = [target convertPoint:point fromView:nil];
    }
    if (traceFile) {
        fprintf(traceFile, "N00_TRACKPAD sequence=%ld type=%s x=%.3f y=%.3f time=%.6f\n",
        (long)sequence, type == NSEventTypeLeftMouseDown ? "down" :
        type == NSEventTypeLeftMouseUp ? "up" : "move", lastGuestPoint.x, lastGuestPoint.y, time);
        fflush(traceFile);
    }
    NSEvent *mouse = [NSEvent mouseEventWithType:type location:point modifierFlags:0
        timestamp:time windowNumber:[gestureWindow windowNumber] context:nil
        eventNumber:sequence clickCount:1 pressure:type == NSEventTypeLeftMouseUp ? 0 : 1];
    [target n00TrackpadMouseEvent:mouse];
}

- (void)finish:(NSTimeInterval)time
{
    BOOL release = pressed;
    suppressTail |= tracking;
    tracking = pressed = NO; /* clear before the receiver can reenter cancel */
    if (release) [self send:NSEventTypeLeftMouseUp at:time];
}

- (void)cancel
{
    [self finish:[[NSProcessInfo processInfo] systemUptime]];
}

- (BOOL)handleEvent:(NSEvent *)event enabled:(BOOL)enabled buttons:(NSUInteger)buttons
{
    NSEventType type = [event type];
    NSEventModifierFlags shortcuts = NSEventModifierFlagShift | NSEventModifierFlagControl |
        NSEventModifierFlagOption | NSEventModifierFlagCommand;
    if (type != NSEventTypeScrollWheel) {
        if (type == NSEventTypeLeftMouseDown || type == NSEventTypeRightMouseDown ||
            type == NSEventTypeOtherMouseDown || type == NSEventTypeKeyDown ||
            (type == NSEventTypeFlagsChanged && ([event modifierFlags] & shortcuts))) [self cancel];
        return tracking && type == NSEventTypeMouseMoved;
    }
    if (disabled) return NO;
    NSEventPhase phase = [event phase], momentum = [event momentumPhase];
    NSTimeInterval time = [event timestamp];
    BOOL owned = [event window] && [event window] == gestureWindow;
    if (momentum != NSEventPhaseNone) {
        if (owned) [self finish:time];
        BOOL consumed = owned && suppressTail;
        if (consumed && traceFile) {
            fprintf(traceFile, "N00_TRACKPAD sequence=%ld host-momentum-suppressed\n", (long)sequence);
            fflush(traceFile);
        }
        if (owned && (momentum & (NSEventPhaseEnded | NSEventPhaseCancelled))) suppressTail = NO;
        return consumed;
    }
    /* Keep ordinary wheels, phase-less devices and shortcut scrolling native. */
    if (![event hasPreciseScrollingDeltas] || phase == NSEventPhaseNone ||
        ([event modifierFlags] & shortcuts)) {
        [self finish:time];
        return NO;
    }
    if (phase & (NSEventPhaseBegan | NSEventPhaseMayBegin)) {
        [self finish:time];
        gestureWindow = nil;
        suppressTail = NO;
        if (![self hit:event]) return NO;
        gestureWindow = [event window];
        suppressTail = YES;
        /* A sequence rejected before READY/focus/absolute mode must not start
         * halfway through when the gate changes or a physical button lifts. */
        if (!enabled || buttons || ![self isReady]) return YES;
        viewport = [self displayRect];
        guestBounds = [target bounds];
        if (NSIsEmptyRect(viewport)) return YES;
        point = [self clamp:[event locationInWindow]];
        tracking = YES;
        ++sequence;
    }
    owned = [event window] && [event window] == gestureWindow;
    if (!tracking) return owned && suppressTail;
    if (!enabled || buttons || !owned || [target window] != gestureWindow ||
        ![gestureWindow isKeyWindow] || !NSEqualRects(viewport, [self displayRect]) ||
        !NSEqualRects(guestBounds, [target bounds])) {
        [self finish:time];
        return owned;
    }
    if (phase & NSEventPhaseCancelled) {
        [self finish:time]; /* cancelled deltas may contain a reversal */
        return YES;
    }
    if (phase & NSEventPhaseMayBegin) return YES;
    CGFloat dx = [event scrollingDeltaX], dy = [event scrollingDeltaY];
    if (!isfinite(dx) || !isfinite(dy)) {
        [self finish:time];
        return YES;
    }
    /* AppKit already applies natural scrolling. Y content deltas point down;
     * window coordinates point up. Existing mouse handling converts to guest
     * coordinates, including scaling, portrait rotation and glass edges. */
    NSPoint next = [self clamp:NSMakePoint(point.x + dx, point.y - dy)];
    if (!NSEqualPoints(next, point)) {
        if (!pressed) {
            pressed = YES;
            [self send:NSEventTypeLeftMouseDown at:time];
            if (!tracking) return YES;
        }
        point = next;
        [self send:NSEventTypeLeftMouseDragged at:time];
    }
    if (phase & NSEventPhaseEnded) [self finish:time];
    return YES;
}
@end
