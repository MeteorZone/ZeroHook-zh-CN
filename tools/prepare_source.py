
#!/usr/bin/env python3
"""Create a build tree from the upstream source plus our translated script."""
import argparse, os, shutil


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--upstream-dir', default='build/upstream-src')
    ap.add_argument('--translated-script', default='build/ZeroHook.zh.ps1')
    ap.add_argument('--out-dir', default='build/build-src')
    args = ap.parse_args()

    up = os.path.abspath(args.upstream_dir)
    out = os.path.abspath(args.out_dir)
    if not os.path.isfile(os.path.join(up, 'ZeroHook.ps1')):
        raise SystemExit('upstream source missing: %s' % up)
    if os.path.isdir(out):
        shutil.rmtree(out)
    shutil.copytree(up, out)
    shutil.copyfile(args.translated_script, os.path.join(out, 'ZeroHook.ps1'))
    print('build tree ready:', out)


if __name__ == '__main__':
    main()
