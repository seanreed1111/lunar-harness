"""Command-line interface for the retrieval module."""

import argparse
import sys
from typing import Any

from .search import retrieve


def main() -> None:
    """Run the retrieval search from command line."""
    parser = argparse.ArgumentParser(
        description="Retrieve documents that share the most words with a query."
    )
    parser.add_argument(
        "query",
        type=str,
        help="The search query string",
    )
    parser.add_argument(
        "--docs",
        type=str,
        nargs="+",
        default=[],
        help="List of documents to search through (space-separated)",
    )
    parser.add_argument(
        "-k",
        type=int,
        default=3,
        help="Number of top documents to return (default: 3)",
    )
    parser.add_argument(
        "--doc-file",
        type=str,
        help="Path to a file containing documents (one per line)",
    )

    args = parser.parse_args()

    # Collect documents from both --docs and --doc-file
    docs: list[str | dict[str, Any]] = args.docs.copy()

    if args.doc_file:
        try:
            with open(args.doc_file) as f:
                file_docs = [line.strip() for line in f if line.strip()]
                docs.extend(file_docs)
        except FileNotFoundError:
            print(f"Error: File '{args.doc_file}' not found.", file=sys.stderr)
            sys.exit(1)

    if not docs:
        print(
            "Error: No documents provided. Use --docs or --doc-file.", file=sys.stderr
        )
        parser.print_help()
        sys.exit(1)

    # Run the retrieval
    results = retrieve(args.query, docs, args.k)

    # Print results
    print(f"Query: '{args.query}'")
    print(f"Top {len(results)} results:")
    for i, (doc, score) in enumerate(results, 1):
        print(f"{i}. [{score} matches] {doc}")


if __name__ == "__main__":
    main()
