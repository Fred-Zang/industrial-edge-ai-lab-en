"""P10 read-only OPC UA client: read tags from a simulated PLC."""

from __future__ import annotations

import argparse
import asyncio
import json

from industrial_edge_lab.opcua.model import MACHINE_IDS
from industrial_edge_lab.opcua.server import NAMESPACE, OBJECT_NAME, VARIABLE_NAMES


async def read_snapshot(url: str, machine_id: str = "MOTOR-001") -> dict[str, object]:
    """Read all variables by BrowseName without writing to the OPC UA address space."""
    if machine_id not in MACHINE_IDS:
        raise ValueError("Unknown machine_id")
    try:
        from asyncua import Client
    except ImportError as exc:
        raise RuntimeError("Missing asyncua library: run make install") from exc
    async with Client(url=url, timeout=5) as client:
        ns = await client.get_namespace_index(NAMESPACE)
        root = await client.nodes.objects.get_child([f"{ns}:{OBJECT_NAME}", f"{ns}:{machine_id}"])
        data = {
            key: await (await root.get_child([f"{ns}:{key}"])).read_value()
            for key in VARIABLE_NAMES
        }
    return {"machine_id": machine_id, "tags": data, "source": "OPC_UA_SIMULATED"}


def main() -> None:
    """Read and display a snapshot of the simulated OPC UA machine."""
    parser = argparse.ArgumentParser(description="Read P10 OPC UA tags")
    parser.add_argument("--url", default="opc.tcp://127.0.0.1:4840/edge-ai-lab/p10/")
    parser.add_argument("--machine", choices=MACHINE_IDS, default="MOTOR-001")
    args = parser.parse_args()
    print(
        json.dumps(asyncio.run(read_snapshot(args.url, args.machine)), indent=2, ensure_ascii=False)
    )


if __name__ == "__main__":
    main()
