"""Package the frozen acceptance extension without copying candidate weights or data."""

import argparse
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from combined_data import digest


def package(args):
    policy = json.loads(args.policy.read_bytes())
    demo = json.loads(args.demo.read_bytes())
    implementation = Path(__file__).with_name("acceptance_policy.py")
    policy_sha = digest(args.policy)
    if (demo["scope"] != "bundled synthetic titles only" or
            demo["frozen_policy_sha256"] != policy_sha or
            digest(implementation) != policy["runtime_policy_sha256"]):
        raise ValueError("The runtime and synthetic receipt must match the frozen policy")
    contents = {"frozen-recall-policy.json": args.policy, "acceptance_policy.py": implementation,
                "README.md": args.instructions, "synthetic-demo.json": args.demo}
    receipt = {"version":policy["version"], "status":"FROZEN_EXPERIMENTAL_PENDING_INDEPENDENT_REVIEW",
               "fallback_manifest_sha256": policy["fallback_manifest_sha256"],
               "selected_cutoffs": {
                   name: {"budget": entry["selected_budget"], "weights_sha256": entry["original_weights_sha256"]}
                   for name,entry in policy["candidates"].items()},
               "files_sha256":{key:digest(path) for key,path in contents.items()}}
    with ZipFile(args.out, "x", compression=ZIP_DEFLATED) as archive:
        for key, path in contents.items():
            archive.write(path, key)
        archive.writestr("manifest.json",json.dumps(receipt,sort_keys=True,indent=2)+"\n")
    with ZipFile(args.out) as archive:
        if archive.testzip() is not None or set(archive.namelist()) != set(contents) | {"manifest.json"}:
            raise ValueError("The extension package failed its integrity check")
    print("Extension ZIP SHA-256",digest(args.out),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("policy","demo","instructions","out"):
        parser.add_argument(f"--{name}",type=Path,required=True)
    package(parser.parse_args())
