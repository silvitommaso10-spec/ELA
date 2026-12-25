/* The stand-in of /usr/bin/security in the fences of Claude Code (M14.7, decisions 65 and 71).

   It always answers 44, «the item is not there», and Claude Code keeps the login in its file. It
   reads neither its arguments nor its input — the login passes there —, writes nothing, logs
   nothing: two instructions. A program and not a script, because the interpreter of a script opens
   the path again, and a link swapped in between makes it run something else (measured). __RESTRICT
   makes dyld ignore the DYLD_* variables.

   In a fence it is called «security»; here it is not, so that nobody meets a program of that name
   in a repository. Built with the command line tools of macOS:

     clang -isysroot /Library/Developer/CommandLineTools/SDKs/MacOSX.sdk -arch arm64 \
       -mmacosx-version-min=14.0 -Os -Wl,-x \
       -Wl,-sectcreate,__RESTRICT,__restrict,/dev/null -o no_keychain no_keychain.c

   Its fingerprint is in standin.py, and a test takes the program apart. */
int main(void) { return 44; }
