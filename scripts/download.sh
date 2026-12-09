#!/bin/bash
# Fetch external artifacts.
#
# Estimated total download size: ~60 MB (ABC source)
# Estimated disk usage after build: ~350 MB (data/downloads/abc_src) + 35 MB binary
#
# The benchmark netlists themselves are tracked in git (data/benchmark/*.jsonl.xz)
# and need no download.  The only external artifact is the ABC logic-synthesis
# system (https://github.com/berkeley-abc/abc), pinned to one commit and built
# as a static binary at data/downloads/bin/abc.  ABC is the tool the paper uses
# for its dc2 / resyn3 optimizations; the gym's benchmark builder uses it, and
# methods may use it as well.  Building needs gcc and make (no root).
#
# Idempotent: skips work that is already done.

set -e

cd /home/user

ABC_COMMIT=29950dc9a755a7426529da7b3a8a74b36c3f8e7c
mkdir -p data/downloads/bin

if [ ! -x data/downloads/bin/abc ]; then
  if [ ! -f data/downloads/abc_src/Makefile ]; then
    rm -rf data/downloads/abc_src
    git init -q data/downloads/abc_src
    git -C data/downloads/abc_src remote add origin https://github.com/berkeley-abc/abc.git
    git -C data/downloads/abc_src fetch -q --depth 1 origin "$ABC_COMMIT"
    git -C data/downloads/abc_src checkout -q FETCH_HEAD
  fi
  make -C data/downloads/abc_src -j"$(nproc)" ABC_USE_NO_READLINE=1 ABC_USE_NO_PTHREADS=1 ABC_MAKE_NO_DEPS=1 LDFLAGS=-static abc
  strip -o data/downloads/bin/abc data/downloads/abc_src/abc || cp data/downloads/abc_src/abc data/downloads/bin/abc
fi
data/downloads/bin/abc -q "version"
