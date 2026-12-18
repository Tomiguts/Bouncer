import argparse
import json

from . import check


def main():
    parser = argparse.ArgumentParser(description="Check package metadata before installation")
    parser.add_argument("text")
    args = parser.parse_args()
    print(json.dumps(check(args.text), indent=2))


if __name__ == "__main__":
    main()
