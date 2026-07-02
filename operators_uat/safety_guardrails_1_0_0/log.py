# -*- coding: utf-8 -*-

import logging


logger = logging.getLogger(__name__)
if not logger.handlers:
    formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    console = logging.StreamHandler()
    console.setLevel(logging.INFO)
    console.setFormatter(formatter)
    logger.addHandler(console)
logger.setLevel(logging.INFO)
