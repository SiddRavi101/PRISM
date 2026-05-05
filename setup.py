from setuptools import setup, find_packages

setup(
    name="prism",
    version="0.1.0",
    description="Policy Regulatory Intelligence and System Mapping",
    packages=find_packages(exclude=["tests*"]),
    python_requires=">=3.10",
    install_requires=[
        "feedparser>=6.0",
        "requests>=2.31",
        "beautifulsoup4>=4.12",
        "lxml>=5.2",
        "python-dotenv>=1.0",
        "pydantic>=2.7",
        "httpx>=0.27",
        "rich>=13.7",
        "jinja2>=3.1",
        "python-dateutil>=2.9",
        "scikit-learn>=1.5",
        "numpy>=1.26",
    ],
    extras_require={
        "dev": ["pytest>=8.2", "pytest-asyncio>=0.23", "responses>=0.25"],
    },
    entry_points={
        "console_scripts": ["prism=main:main"],
    },
)
