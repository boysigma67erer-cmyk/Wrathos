#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Unit tests for tools/initramfs.py normalize(): the same tree packed on two filesystems must give the
same bytes, and normalizing must not change anything the kernel or the lint looks at."""
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import initramfs as I  # noqa: E402


def entry(name, ino, dev=(8, 1), mode=0o100644, body=b"", nlink=1):
    return I.Entry(name=name, ino=ino, mode=mode, uid=0, gid=0, nlink=nlink, mtime=0,
                   devmajor=dev[0], devminor=dev[1], rdevmajor=0, rdevminor=0, body=body)


def tree(inos, dev):
    names = [("init", b"#!"), ("bin/busybox", b"ELF"), ("bin/sh", b"/bin/busybox"), ("etc/passwd", b"root:x")]
    return [entry(n, i, dev, body=b) for (n, b), i in zip(names, inos)]


class Normalize(unittest.TestCase):
    def test_same_tree_on_different_filesystems_packs_identically(self):
        a = I.build(I.normalize(tree([101, 205, 3, 4000], (8, 1))), b"\0" * 512)
        b = I.build(I.normalize(tree([9, 8, 7, 6], (259, 3))), b"\0" * 512)
        self.assertEqual(a, b)

    def test_unnormalized_archives_do_differ(self):
        # guards the test above: if the raw archives were already equal, it would prove nothing
        a = I.build(tree([101, 205, 3, 4000], (8, 1)))
        b = I.build(tree([9, 8, 7, 6], (259, 3)))
        self.assertNotEqual(a, b)

    def test_hard_links_stay_linked_and_others_stay_apart(self):
        es = [entry("a", 50, nlink=2), entry("b", 50, nlink=2), entry("c", 51), entry("d", 52)]
        I.normalize(es)
        self.assertEqual(es[0].ino, es[1].ino)
        self.assertEqual(len({e.ino for e in es}), 3)
        self.assertTrue(all((e.devmajor, e.devminor) == (0, 0) for e in es))

    def test_same_inode_number_on_different_devices_is_not_a_link(self):
        es = [entry("a", 5, dev=(8, 1)), entry("b", 5, dev=(8, 2))]
        I.normalize(es)
        self.assertNotEqual(es[0].ino, es[1].ino)

    def test_nothing_the_kernel_or_lint_reads_changes(self):
        before = tree([101, 205, 3, 4000], (8, 1))
        snap = [(e.name, e.mode, e.uid, e.gid, e.nlink, e.mtime, e.body) for e in before]
        after = I.normalize(before)
        self.assertEqual(snap, [(e.name, e.mode, e.uid, e.gid, e.nlink, e.mtime, e.body) for e in after])
        self.assertEqual([e.name for e in after], ["init", "bin/busybox", "bin/sh", "etc/passwd"])

    def test_inode_numbers_are_nonzero_and_in_order_of_appearance(self):
        es = I.normalize(tree([900, 10, 500, 20], (8, 1)))
        self.assertEqual([e.ino for e in es], [1, 2, 3, 4])

    def test_cli_filter_roundtrips_through_parse_and_keeps_the_tail(self):
        raw = I.build(tree([11, 22, 33, 44], (8, 1)), b"\0" * 1024)
        out = subprocess.run([sys.executable, "-B", os.path.join(ROOT, "tools", "initramfs.py"), "normalize"],
                             input=raw, capture_output=True, check=True).stdout
        entries, tail = I.parse(out)
        self.assertEqual(tail, b"\0" * 1024)
        self.assertEqual([e.ino for e in entries], [1, 2, 3, 4])
        self.assertEqual(I.build(entries, tail), out)

    def test_normalizing_twice_changes_nothing(self):
        once = I.build(I.normalize(tree([7, 3, 9, 1], (8, 1))))
        entries, tail = I.parse(once)
        self.assertEqual(I.build(I.normalize(entries), tail), once)


if __name__ == "__main__":
    unittest.main(verbosity=1)
