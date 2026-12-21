<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

`tail_new_lines` takes and returns the cursor as a byte offset, instead of a number of
lines, and reads only the bytes after it, instead of the whole file at each call. A
cursor obtained from a previous call keeps working; a cursor computed by hand as a
number of lines must be replaced by the byte offset of the end of these lines.
