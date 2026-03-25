from setuptools import setup

setup(
    name="ggls",
    version="1.0.0",
    description="Git Global List & Stage — recursively list / git-add files filtered by name and size",
    long_description=open("README.md", encoding="utf-8").read() if __import__("os").path.exists("README.md") else "",
    long_description_content_type="text/markdown",
    author="Your Name",
    python_requires=">=3.8",
    py_modules=["gittools.ggls"],
    install_requires=[],
    entry_points={
        "console_scripts": [
            "ggls=gittools.ggls:main",
        ],
    },
)
