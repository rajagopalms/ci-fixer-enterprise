"""Allow ``python -m ci_fixer`` so the trusted workflow can run from source without installing."""

import sys

from ci_fixer.runner import main

sys.exit(main())
