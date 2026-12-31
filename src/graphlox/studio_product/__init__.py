"""GraphLox Product Layer — isolated, local-first developer product package.

Wraps reusable GraphLox engines without modifying any frozen research algorithm
(`ADCO v1.1`, `ADCO v1.2.1`, Spec 37, or versioned benchmark candidates).
"""

from graphlox.studio_product.config import (
    DEFAULT_CONFIG_FILENAME,
    DEFAULT_IGNORE_PATTERNS,
    DEFAULT_SECRET_PATTERNS,
    ProductConfig,
    load_product_config,
    save_product_config,
)
from graphlox.studio_product.service import GraphLoxProductService, PRODUCT_VERSION
from graphlox.studio_product.telemetry import TelemetryStore

__all__ = [
    "DEFAULT_CONFIG_FILENAME",
    "DEFAULT_IGNORE_PATTERNS",
    "DEFAULT_SECRET_PATTERNS",
    "PRODUCT_VERSION",
    "GraphLoxProductService",
    "ProductConfig",
    "TelemetryStore",
    "load_product_config",
    "save_product_config",
]
