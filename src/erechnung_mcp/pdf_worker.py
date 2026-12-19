"""One-shot helper. Read a PDF on stdin, emit only the selected XML on stdout."""

import io
import sys


def main():
    if sys.platform.startswith("linux"):
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (384 * 1024**2,) * 2)
        resource.setrlimit(resource.RLIMIT_CPU, (8, 8))
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(sys.stdin.buffer.read(16 * 1024**2 + 1)))
    if reader.is_encrypted:
        return 1
    matches = []
    for i, attachment in enumerate(reader.attachment_list):
        if i >= 32:
            return 1
        if attachment.name.casefold() in {
            "factur-x.xml",
            "zugferd-invoice.xml",
            "zugferd.xml",
            "xrechnung.xml",
        }:
            matches.append(attachment)
    if len(matches) != 1:
        return 1
    data = matches[0].content
    if len(data) > 4 * 1024**2:
        return 1
    sys.stdout.buffer.write(data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
