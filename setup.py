from setuptools import setup, find_packages

setup(
    name="payment-transaction-analyzer",
    version="1.0.0",
    packages=find_packages(),
    install_requires=[
        "pandas>=2.0",
        "click>=8.1",
        "tabulate>=0.9",
        "matplotlib>=3.7",
        "python-dotenv>=1.0",
        "rich>=13.0",
    ],
    entry_points={
        "console_scripts": [
            "pta=src.cli:cli",
        ],
    },
    python_requires=">=3.10",
)
