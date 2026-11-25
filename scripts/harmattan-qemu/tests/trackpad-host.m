/* SPDX-License-Identifier: GPL-2.0-or-later */
#import <Cocoa/Cocoa.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../../../ports/qemu-n00/n00-trackpad.h"

static void check(BOOL value, const char *message)
{
    if (!value) { fprintf(stderr, "FAIL: %s\n", message); exit(1); }
}

@interface TestWindow : NSWindow
@property BOOL focused;
@end
@implementation TestWindow
- (BOOL)isKeyWindow { return self.focused; }
@end

@interface TestScroll : NSEvent
@property NSEventType kind;
@property NSEventPhase direct, momentum;
@property CGFloat dx, dy;
@property BOOL precise;
@property NSEventModifierFlags flags;
@property NSPoint location;
@property(assign) NSWindow *owner;
@end
@implementation TestScroll
- (NSEventType)type { return self.kind; }
- (NSEventPhase)phase { return self.direct; }
- (NSEventPhase)momentumPhase { return self.momentum; }
- (CGFloat)scrollingDeltaX { return self.dx; }
- (CGFloat)scrollingDeltaY { return self.dy; }
- (BOOL)hasPreciseScrollingDeltas { return self.precise; }
- (NSEventModifierFlags)modifierFlags { return self.flags; }
- (NSPoint)locationInWindow { return self.location; }
- (NSWindow *)window { return self.owner; }
- (NSTimeInterval)timestamp { return 12.5; }
@end

@interface Target : NSView <N00TrackpadTarget>
@property(retain) NSMutableArray *events;
@property(assign) N00Trackpad *trackpad;
@end
@implementation Target
- (void)n00TrackpadMouseEvent:(NSEvent *)event
{
    NSPoint p = [self convertPoint:[event locationInWindow] fromView:nil];
    [self.events addObject:@{ @"type": @([event type]), @"x": @(p.x), @"y": @(p.y) }];
    if ([event type] == NSEventTypeLeftMouseUp) [self.trackpad cancel];
}
- (void)dealloc { [self.events release]; [super dealloc]; }
@end

static void expect(Target *view, NSUInteger index, NSEventType type, double x, double y)
{
    check(view.events.count > index, "missing touch event");
    NSDictionary *event = view.events[index];
    check([event[@"type"] unsignedIntegerValue] == type, "wrong touch phase");
    check(fabs([event[@"x"] doubleValue] - x) < .001, "wrong scaled X coordinate");
    check(fabs([event[@"y"] doubleValue] - y) < .001, "wrong scaled Y coordinate");
}

int main(int argc, const char **argv)
{
    @autoreleasepool {
        check(argc == 2, "one test case required");
        [NSApplication sharedApplication];
        TestWindow *window = [[TestWindow alloc] initWithContentRect:NSMakeRect(0, 0, 320, 520)
            styleMask:NSWindowStyleMaskTitled backing:NSBackingStoreBuffered defer:NO];
        window.focused = YES;
        Target *view = [[Target alloc] initWithFrame:NSMakeRect(40, 60, 240, 432)];
        view.events = [NSMutableArray array];
        [[window contentView] addSubview:view];
        [view setBoundsSize:NSMakeSize(480, 864)];
        N00Trackpad *trackpad = [[N00Trackpad alloc] initWithView:view];
        view.trackpad = trackpad;
        TestScroll *event = [[[TestScroll alloc] init] autorelease];
        event.kind = NSEventTypeScrollWheel;
        event.owner = window;
        event.precise = YES;
        event.location = NSMakePoint(160, 276);
        event.direct = NSEventPhaseBegan;
        BOOL (^feed)(BOOL, NSUInteger) = ^BOOL(BOOL enabled, NSUInteger buttons) {
            return [trackpad handleEvent:event enabled:enabled buttons:buttons];
        };
        const char *mode = argv[1];
        if (!strcmp(mode, "axes")) {
            event.dx = 12; event.dy = -20;
            check(feed(YES, 0), "two axes consumed");
            expect(view, 0, NSEventTypeLeftMouseDown, 240, 432);
            expect(view, 1, NSEventTypeLeftMouseDragged, 264, 472);
            event.direct = NSEventPhaseChanged; event.dx = -6; event.dy = 10;
            feed(YES, 0);
            expect(view, 2, NSEventTypeLeftMouseDragged, 252, 452);
            event.direct = NSEventPhaseEnded; event.dx = event.dy = 0;
            feed(YES, 0);
            expect(view, 3, NSEventTypeLeftMouseUp, 252, 452);
            check(view.events.count == 4, "one down and one up, including reentrant cancellation");
        } else if (!strcmp(mode, "momentum")) {
            event.dy = 20; feed(YES, 0);
            event.direct = NSEventPhaseEnded; event.dy = 0; feed(YES, 0);
            event.direct = NSEventPhaseNone; event.momentum = NSEventPhaseBegan; event.dy = 90;
            check(feed(YES, 0), "host momentum consumed");
            event.momentum = NSEventPhaseChanged; check(feed(YES, 0), "momentum continuation consumed");
            event.momentum = NSEventPhaseEnded; check(feed(YES, 0), "momentum end consumed");
            check(view.events.count == 3, "no second drag or wheel during guest inertia");
        } else if (!strcmp(mode, "stationary")) {
            event.direct = NSEventPhaseMayBegin; feed(YES, 0);
            event.direct = NSEventPhaseBegan; feed(YES, 0);
            event.direct = NSEventPhaseEnded; feed(YES, 0);
            check(view.events.count == 0, "resting fingers must not click");
        } else if (!strcmp(mode, "cancel")) {
            event.dx = 15; feed(YES, 0);
            event.direct = NSEventPhaseCancelled; event.dx = -150; feed(YES, 0);
            expect(view, 2, NSEventTypeLeftMouseUp, 270, 432);
            event.direct = NSEventPhaseChanged; check(feed(YES, 0), "cancelled tail consumed");
            check(view.events.count == 3, "cancel has no reversal or revived touch");
        } else if (!strcmp(mode, "bounds")) {
            event.dx = 1000; event.dy = -1000; feed(YES, 0);
            expect(view, 1, NSEventTypeLeftMouseDragged, 480, 864);
            event.direct = NSEventPhaseChanged; feed(YES, 0);
            check(view.events.count == 2, "clamped motion cannot restart touch");
            event.dx = -10; event.dy = 10; feed(YES, 0);
            expect(view, 2, NSEventTypeLeftMouseDragged, 460, 844);
        } else if (!strcmp(mode, "resize") || !strcmp(mode, "focus")) {
            event.dy = 10; feed(YES, 0);
            if (!strcmp(mode, "resize")) [view setFrameSize:NSMakeSize(120, 216)];
            else window.focused = NO;
            event.direct = NSEventPhaseChanged; feed(YES, 0);
            check(view.events.count == 3, "layout/focus change releases touch");
            expect(view, 2, NSEventTypeLeftMouseUp, 240, 412);
            window.focused = YES; feed(YES, 0);
            check(view.events.count == 3, "interrupted sequence cannot resume");
        } else if (!strcmp(mode, "gate")) {
            event.dy = 10; check(feed(NO, 0), "blocked start consumed");
            event.direct = NSEventPhaseChanged; feed(YES, 0);
            check(view.events.count == 0, "READY cannot admit half a gesture");
            event.direct = NSEventPhaseBegan; feed(YES, 0);
            check(view.events.count == 2, "fresh gesture after READY works");
            event.direct = NSEventPhaseChanged; feed(NO, 0);
            check(view.events.count == 3, "gate closing releases touch");
        } else if (!strcmp(mode, "buttons")) {
            event.dy = 10; feed(YES, 1);
            event.direct = NSEventPhaseChanged; feed(YES, 0);
            check(view.events.count == 0, "physical drag never shares touch state");
            event.direct = NSEventPhaseBegan; feed(YES, 0);
            event.kind = NSEventTypeLeftMouseDown;
            check(!feed(YES, 1), "physical click proceeds after touch release");
            check(view.events.count == 3, "physical down cancels synthetic touch");
        } else if (!strcmp(mode, "wheel")) {
            event.dy = 10; event.precise = NO;
            check(!feed(YES, 0), "ordinary wheel preserved");
            event.precise = YES; event.direct = NSEventPhaseNone;
            check(!feed(YES, 0), "phase-less precise device preserved");
            event.direct = NSEventPhaseBegan; event.flags = NSEventModifierFlagCommand;
            check(!feed(YES, 0), "shortcut scrolling preserved");
            check(view.events.count == 0, "wheels do not touch");
        } else if (!strcmp(mode, "hit")) {
            event.location = NSMakePoint(10, 10); event.dx = 10;
            check(!feed(YES, 0), "outside framebuffer stays outside");
            event.direct = NSEventPhaseChanged; event.location = NSMakePoint(160, 276);
            check(!feed(YES, 0), "entering mid-gesture cannot capture");
            event.direct = NSEventPhaseBegan;
            NSView *overlay = [[[NSView alloc] initWithFrame:[view bounds]] autorelease];
            [view addSubview:overlay];
            check(!feed(YES, 0), "boot overlay blocks capture");
            check(view.events.count == 0, "outside and overlay produce no touch");
        } else if (!strcmp(mode, "invalid")) {
            event.dx = 10; feed(YES, 0);
            event.direct = NSEventPhaseChanged; event.dx = NAN; feed(YES, 0);
            check(view.events.count == 3, "nonfinite delta releases instead of corrupting position");
        } else if (!strcmp(mode, "ready-file")) {
            event.dy = 10; feed(YES, 0);
            check(view.events.count == 0, "missing ready marker blocks input");
            NSString *path = [NSString stringWithUTF8String:getenv("N00_COCOA_TRACKPAD_READY")];
            [@"ready\n" writeToFile:path atomically:YES encoding:NSUTF8StringEncoding error:NULL];
            event.direct = NSEventPhaseChanged; feed(YES, 0);
            check(view.events.count == 0, "ready file does not admit continuation");
            event.direct = NSEventPhaseBegan; feed(YES, 0);
            check(view.events.count == 2, "ready file admits next gesture");
        } else if (!strcmp(mode, "disabled")) {
            event.dy = 10; check(!feed(YES, 0), "explicit disable preserves old path");
            check(view.events.count == 0, "disabled adapter has no touches");
        } else { check(NO, "unknown case"); }
        [trackpad cancel];
        view.trackpad = nil;
        [trackpad release];
        [view release];
        [window release];
        printf("PASS: %s\n", mode);
    }
    return 0;
}
