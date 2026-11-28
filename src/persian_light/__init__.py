"""Procedural Persian geometry and light.

The engine-independent core of the Persian World project. ``core`` holds what every
world shares (geometry, layouts, meshes, exporters); each world has its own grammar
package (``persia`` is the first). ``persian-light build-assets`` writes every world's
assets, namespaced by world, plus one manifest.
"""

__version__ = "0.1.0"
