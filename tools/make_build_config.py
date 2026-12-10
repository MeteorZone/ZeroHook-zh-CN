
#!/usr/bin/env python3
"""Create the CI build config from config.json plus CI overrides."""
import argparse, json


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', default='config.json')
    ap.add_argument('--out', default='build/config-ci.json')
    ap.add_argument('--fork-repo', default='')
    args = ap.parse_args()
    cfg = json.load(open(args.config, encoding='utf-8'))
    if args.fork_repo:
        cfg['forkRepo'] = args.fork_repo.strip()
    json.dump(cfg, open(args.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('build config:', args.out, '| forkRepo:', cfg.get('forkRepo') or '(not patched)')


if __name__ == '__main__':
    main()
