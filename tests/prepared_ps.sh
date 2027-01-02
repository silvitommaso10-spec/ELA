#!/bin/sh
# The ps of a test (tests/prepared_ps.py): what it does is in the folder of that test. One file for
# all of them, because a Mac examines every new program the first time it is run: a new one for each
# test took two seconds of it, with the suite in more processes.
. "$PREPARED_PS/body"
