#import <Foundation/Foundation.h>
#import <dlfcn.h>

@interface NSObject (ReplacementAPI)
- (void)setShortcut:(NSString *)shortcut;
- (void)setPhrase:(NSString *)phrase;
- (void)setNeedsSaveToCloud:(BOOL)value;
- (void)addEntries:(NSArray *)add removeEntries:(NSArray *)remove
    withCompletionHandler:(void (^)(NSError *))completion;
@end

int main(int argc, const char *argv[]) {
    @autoreleasepool {
        if (argc != 2) return 2;
        dlopen("/System/Library/PrivateFrameworks/KeyboardServices.framework/KeyboardServices",
               RTLD_LAZY | RTLD_LOCAL);
        Class entryClass = NSClassFromString(@"_KSTextReplacementEntry");
        id store = [[NSClassFromString(@"_KSTextReplacementClientStore") alloc] init];
        if (!entryClass || ![store respondsToSelector:@selector(addEntries:removeEntries:withCompletionHandler:)]) return 3;
        NSError *error = nil;
        NSData *data = [NSData dataWithContentsOfFile:@(argv[1])];
        NSArray *rows = data ? [NSJSONSerialization JSONObjectWithData:data options:0 error:&error] : nil;
        if (error || ![rows isKindOfClass:NSArray.class] || rows.count > 100) return 4;
        NSMutableArray *entries = [NSMutableArray array];
        for (NSDictionary *row in rows) {
            NSString *shortcut = row[@"replace"], *phrase = row[@"with"];
            if (![shortcut isKindOfClass:NSString.class] || !shortcut.length ||
                ![phrase isKindOfClass:NSString.class] || !phrase.length) return 5;
            id entry = [[entryClass alloc] init];
            [entry setShortcut:shortcut];
            [entry setPhrase:phrase];
            [entry setNeedsSaveToCloud:YES];
            [entries addObject:entry];
        }
        __block BOOL done = NO;
        __block NSError *completionError = nil;
        [store addEntries:entries removeEntries:@[] withCompletionHandler:^(NSError *value) {
            completionError = value;
            done = YES;
        }];
        NSDate *deadline = [NSDate dateWithTimeIntervalSinceNow:20];
        while (!done && deadline.timeIntervalSinceNow > 0)
            [[NSRunLoop currentRunLoop] runUntilDate:[NSDate dateWithTimeIntervalSinceNow:0.05]];
        NSDictionary *receipt = @{@"completed": @(done),
                                  @"error_domain": completionError.domain ?: @"",
                                  @"error_code": @(completionError.code),
                                  @"submitted": @(entries.count)};
        NSData *output = [NSJSONSerialization dataWithJSONObject:receipt options:0 error:nil];
        puts([[NSString alloc] initWithData:output encoding:NSUTF8StringEncoding].UTF8String);
        return done ? 0 : 6;
    }
}
