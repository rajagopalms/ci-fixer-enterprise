"""Lets the workflow start CI Fixer with ``python -m ci_fixer``.

Python runs this file when a package is started with ``-m``. Running it this way means CI Fixer
doesn't need to be installed first, so the workflow that holds secrets downloads nothing.
"""

import sys

from ci_fixer.runner import main

sys.exit(main())
