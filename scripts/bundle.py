"""Reproducible MCPB file. Store uncompressed to avoid zlib version differences."""
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo

with ZipFile("erechnung-mcp.mcpb", "w") as archive:
    for entry in ("manifest.json", "server/index.js", "LICENSE", "NOTICE"):
        source = Path("mcpb", entry) if "/" in entry or entry.endswith(".json") else Path(entry)
        info = ZipInfo(entry, date_time=(2026, 12, 19, 0, 0, 0))
        info.create_system = 3
        info.external_attr = 0o100644 << 16
        archive.writestr(info, source.read_bytes(), compress_type=ZIP_STORED)
