"""Build the SCF Web Function package. Configure the key on the server only."""
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent.parent

if __name__ == "__main__":
    with ZipFile(sys.argv[1], "w") as bundle:
        for name in ("course-service/server.mjs", "pages/course-import.js", "pages/course-vision.js"):
            bundle.writestr(name, (ROOT / name).read_bytes(), compress_type=ZIP_DEFLATED)
        bundle.writestr("package.json", '{"type":"module"}')
        bundle.writestr("main.mjs", "import {courseServer} from './course-service/server.mjs';\n"
                        "courseServer().listen(9000, '0.0.0.0');\n")
        boot = ZipInfo("scf_bootstrap")
        boot.create_system = 3
        boot.external_attr = 0o100755 << 16
        bundle.writestr(boot, "#!/bin/bash\nset -eu\nexec /var/lang/node18/bin/node /var/user/main.mjs\n")
