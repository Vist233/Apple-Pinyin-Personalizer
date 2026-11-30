#import <Foundation/Foundation.h>
#import <Carbon/Carbon.h>
#import <dlfcn.h>

// These private selectors are checked at runtime and were inspected on macOS 27.2.
// The program uses Apple's conversion and selection code; it never edits its database.
@interface NSObject (AppleChineseEngine)
- (id)initWithInputModeName:(NSString *)name scriptType:(NSUInteger)script;
+ (id)preferencesForInputMode:(NSString *)mode;
+ (id)sharedInstance;
- (NSUInteger)scriptType;
- (int)inputMethodType;
- (BOOL)adjustsWordFrequency;
- (BOOL)showsAssociatedWords;
- (BOOL)autocorrectionEnabled;
- (BOOL)fuzzyPinyinEnabled;
- (void)setAdjustsWordFrequency:(BOOL)enabled;
- (void)setAutocorrectionEnabled:(BOOL)enabled;
- (void)setFuzzyPinyinEnabled:(BOOL)enabled;
- (void)setShowCompletionCandidates:(BOOL)enabled;
- (void)setStringContext:(NSString *)text;
- (void)setLeftDocumentContext:(NSString *)text;
- (void)setPrivateMode:(BOOL)enabled;
- (id)mecabraEnvironment;
- (BOOL)addInput:(NSString *)input;
- (NSArray *)candidates;
- (NSString *)inputText;
- (NSString *)unconvertedInputText;
- (NSString *)composedText;
- (NSString *)composedTextForCommitting;
- (NSString *)committedCandidatesText;
- (NSString *)surface;
- (NSString *)reading;
- (BOOL)isLearningDictionaryCandidate;
- (BOOL)isCompositionCandidate;
- (BOOL)commitCandidate:(id)candidate;
- (void)reset;
- (void)flushDynamicData;
- (void)acceptInlineCandidates;
- (void)adjustEnvironment:(NSInteger)action;
@end

static NSDictionary *candidateRecord(id candidate) {
    return @{@"surface": [candidate surface] ?: @"",
             @"reading": [candidate reading] ?: @"",
             @"learned": @([candidate isLearningDictionaryCandidate]),
             @"composition": @([candidate isCompositionCandidate])};
}

static NSArray *candidateRecords(id engine) {
    NSMutableArray *result = [NSMutableArray array];
    for (id candidate in [engine candidates]) {
        if (result.count == 64) break;
        [result addObject:candidateRecord(candidate)];
    }
    return result;
}

static id createEngine(NSString *context) {
    NSString *mode = @"com.apple.inputmethod.SCIM.ITABC";
    id preferences = [NSClassFromString(@"CIMPreferences") preferencesForInputMode:mode];
    if ([preferences scriptType] != 0) [NSException raise:@"UnsupportedScript" format:@"Expected simplified Chinese"];
    id engine = [[NSClassFromString(@"CIMMecabraEngine") alloc] initWithInputModeName:mode scriptType:0];
    if (!engine || [engine inputMethodType] != 2)
        [NSException raise:@"UnsupportedEngine" format:@"Unexpected native engine"];
    [engine setAdjustsWordFrequency:[preferences adjustsWordFrequency]];
    [engine setAutocorrectionEnabled:[preferences autocorrectionEnabled]];
    [engine setFuzzyPinyinEnabled:[preferences fuzzyPinyinEnabled]];
    [engine setShowCompletionCandidates:NO];
    // Queries never accept a candidate. Keep personalization visible while reading.
    [[engine mecabraEnvironment] setPrivateMode:NO];
    if (context.length) {
        [engine setStringContext:context];
        [[engine mecabraEnvironment] setLeftDocumentContext:context];
    }
    return engine;
}

static NSDictionary *handleRequest(NSDictionary *request) {
    NSString *operation = request[@"op"] ?: @"query";
    if ([operation isEqual:@"source-info"]) {
        TISInputSourceRef source = TISCopyCurrentKeyboardInputSource();
        NSString *identifier = (__bridge NSString *)TISGetInputSourceProperty(source, kTISPropertyInputSourceID);
        NSDictionary *result = @{@"identifier": identifier ?: @""};
        CFRelease(source);
        return result;
    }
    if ([operation isEqual:@"source-select"]) {
        NSString *identifier = request[@"identifier"];
        if (![identifier isKindOfClass:NSString.class])
            [NSException raise:@"InvalidSource" format:@"Expected an enabled source identifier"];
        NSDictionary *filter = @{(__bridge NSString *)kTISPropertyInputSourceID: identifier,
                                 (__bridge NSString *)kTISPropertyInputSourceIsEnabled: @YES};
        NSArray *sources = CFBridgingRelease(TISCreateInputSourceList((__bridge CFDictionaryRef)filter, false));
        if (!sources.count || TISSelectInputSource((__bridge TISInputSourceRef)sources[0]) != noErr)
            [NSException raise:@"SourceSelectionFailed" format:@"Could not select the enabled input source"];
        return @{@"identifier": identifier, @"selected": @YES};
    }
    if ([operation isEqual:@"info"]) {
        id preferences = [NSClassFromString(@"CIMPreferences") preferencesForInputMode:@"com.apple.inputmethod.SCIM.ITABC"];
        return @{@"script": @([preferences scriptType]),
                 @"adjust_word_frequency": @([preferences adjustsWordFrequency]),
                 @"associated_words": @([preferences showsAssociatedWords]),
                 @"autocorrection": @([preferences autocorrectionEnabled]),
                 @"fuzzy_pinyin": @([preferences fuzzyPinyinEnabled])};
    }
    BOOL training = [operation isEqual:@"train"];
    NSOperatingSystemVersion version = NSProcessInfo.processInfo.operatingSystemVersion;
    if (training && (version.majorVersion != 27 || version.minorVersion != 2))
        [NSException raise:@"UnsupportedRuntime" format:@"Learning has only been verified on macOS 27.2"];
    BOOL selecting = training || [operation isEqual:@"plan"];
    if (!selecting && ![operation isEqual:@"query"])
        [NSException raise:@"InvalidOperation" format:@"Unknown operation"];
    NSString *pinyin = request[@"pinyin"];
    NSString *target = request[@"target"] ?: @"";
    NSCharacterSet *allowed = [NSCharacterSet characterSetWithCharactersInString:@"abcdefghijklmnopqrstuvwxyz'"];
    if (![pinyin isKindOfClass:NSString.class] || !pinyin.length ||
        [pinyin rangeOfCharacterFromSet:allowed.invertedSet].location != NSNotFound || pinyin.length > 180)
        [NSException raise:@"InvalidInput" format:@"Expected up to 180 lowercase pinyin letters"];
    if (selecting && (!target.length || target.length > 40))
        [NSException raise:@"InvalidTarget" format:@"Expected a short target"];
    id engine = createEngine(request[@"context"] ?: @"");
    if ([operation isEqual:@"plan"]) [[engine mecabraEnvironment] setPrivateMode:YES];
    [engine addInput:pinyin];
    NSMutableDictionary *result = [@{@"op":operation, @"pinyin":pinyin,
        @"candidates":candidateRecords(engine), @"composed": [engine composedText] ?: @""} mutableCopy];
    NSUInteger targetIndex = [[engine candidates] indexOfObjectPassingTest:^BOOL(id candidate, NSUInteger index, BOOL *stop) {
        (void)index; (void)stop;
        return [[candidate surface] isEqual:target];
    }];
    result[@"target_rank"] = targetIndex == NSNotFound ? (id)NSNull.null : @(targetIndex + 1);
    if (!selecting) {
        [engine reset];
        return result;
    }
    NSMutableArray *steps = [NSMutableArray array];
    NSMutableString *selected = [NSMutableString string];
    for (NSUInteger step = 0; step < target.length && selected.length < target.length; step++) {
        NSString *remaining = [target substringFromIndex:selected.length];
        id best = nil;
        for (id candidate in [engine candidates]) {
            NSString *surface = [candidate surface];
            if (surface.length && [remaining hasPrefix:surface] &&
                (!best || surface.length > [[best surface] length])) best = candidate;
        }
        if (!best) {
            result[@"error"] = @"target_not_selectable";
            break;
        }
        NSString *surface = [[best surface] copy];
        NSString *beforeInput = [[engine inputText] copy];
        BOOL complete = [engine commitCandidate:best];
        [selected appendString:surface];
        [steps addObject:@{@"selected":surface, @"complete":@(complete),
            @"input_before":beforeInput ?: @"", @"input_after":[engine inputText] ?: @"",
            @"committed":[engine committedCandidatesText] ?: @"",
            @"composed":[engine composedTextForCommitting] ?: @""}];
        if (complete) break;
    }
    result[@"steps"] = steps;
    result[@"selected"] = selected;
    result[@"native_committed"] = [engine committedCandidatesText] ?: @"";
    result[@"native_composed"] = [engine composedTextForCommitting] ?: @"";
    result[@"success"] = @([selected isEqual:target] && [[engine committedCandidatesText] isEqual:target]);
    if ([result[@"success"] boolValue]) {
        NSString *document = [(request[@"context"] ?: @"") stringByAppendingString:target];
        [[engine mecabraEnvironment] setLeftDocumentContext:document];
        [[engine mecabraEnvironment] acceptInlineCandidates];
        // The system uses action 4 before replacing a previously committed candidate.
        [[engine mecabraEnvironment] adjustEnvironment:4];
    }
    if (training) [[NSClassFromString(@"CIMMecabraController") sharedInstance] flushDynamicData];
    [engine reset];
    return result;
}

int main(void) {
    @autoreleasepool {
        void *handle = dlopen("/System/Library/PrivateFrameworks/CoreChineseEngine.framework/CoreChineseEngine", RTLD_LAZY | RTLD_LOCAL);
        if (!handle) { fprintf(stderr, "%s\n", dlerror()); return 1; }
        Class engineClass = NSClassFromString(@"CIMMecabraEngine");
        for (NSString *name in @[@"addInput:", @"commitCandidate:", @"candidates", @"mecabraEnvironment", @"reset"])
            if (![engineClass instancesRespondToSelector:NSSelectorFromString(name)]) return 3;
        char *line = NULL;
        size_t capacity = 0;
        while (getline(&line, &capacity, stdin) > 0) {
            @autoreleasepool {
                NSDictionary *response;
                @try {
                    NSData *data = [@(line) dataUsingEncoding:NSUTF8StringEncoding];
                    NSError *error = nil;
                    id request = [NSJSONSerialization JSONObjectWithData:data options:0 error:&error];
                    if (![request isKindOfClass:NSDictionary.class])
                        [NSException raise:@"InvalidJSON" format:@"%@", error];
                    response = handleRequest(request);
                } @catch (NSException *error) {
                    response = @{@"error":error.name, @"message":error.reason ?: @""};
                }
                NSData *data = [NSJSONSerialization dataWithJSONObject:response options:NSJSONWritingSortedKeys error:NULL];
                fwrite(data.bytes, 1, data.length, stdout);
                fputc('\n', stdout);
                fflush(stdout);
            }
        }
        free(line);
    }
}
