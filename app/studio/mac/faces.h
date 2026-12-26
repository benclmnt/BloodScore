// SPDX-License-Identifier: MIT
// Our own fonts, also where macOS doesn't know them (`faces_mac.m`).
#import <CoreText/CoreText.h>
#import <Foundation/Foundation.h>

// Makes the font files of a folder available by family name; returns how many there are.
NSUInteger faces_add(NSURL *folder);
// The font of ours for this family and style at size 1000, or NULL if none of our files is of that family. The caller releases it.
CTFontRef faces_make(NSString *family, CTFontSymbolicTraits traits);
// Whether a line of text set in `font` is drawn with it.
bool faces_draws(CTFontRef font);
// Whether it is the font of boxes that stands in where nothing has a character.
bool faces_is_box(CTFontRef font);
// The first font of ours that has the character at `at`, and its glyph; or NULL, and it is counted as a box.
CTFontRef faces_with(NSString *text, CFIndex at, CGGlyph *glyph);
