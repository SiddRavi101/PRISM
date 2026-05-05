"""Shared fixtures for PRISM tests."""
from __future__ import annotations
from datetime import datetime
from pathlib import Path

import pytest

from prism.ingestion.models import (
    DocumentType, ExtractionMetadata, PolicyDocument, PolicySource
)
from prism.delta.nist_loader import NISTCatalog

DATA_DIR = Path(__file__).parent.parent / "data"


@pytest.fixture
def nist_catalog():
    return NISTCatalog(DATA_DIR / "nist_800_53_rev5.json")


@pytest.fixture
def sample_doc_high_confidence():
    return PolicyDocument(
        id="FR-TEST-001",
        source=PolicySource.FEDERAL_REGISTER,
        doc_type=DocumentType.RULE,
        title="Strengthening Multi-Factor Authentication Requirements for Federal Systems",
        abstract=(
            "This rule mandates multi-factor authentication (MFA) for all privileged "
            "user accounts accessing federal information systems. Agencies shall implement "
            "PIV or equivalent authenticator management controls. Remote access and VPN "
            "connections must enforce MFA. Incident reporting timelines for MFA bypass "
            "events are reduced to 24 hours. Vulnerability scanning of authentication "
            "components must occur quarterly."
        ),
        full_text=(
            "SUMMARY: The Cybersecurity and Infrastructure Security Agency (CISA) issues "
            "this rule to require multi-factor authentication (MFA) for privileged accounts. "
            "Account management policies must be updated. Access control and identity "
            "authentication procedures shall be documented in the System Security Plan (SSP). "
            "Agencies must conduct a risk assessment within 60 days. Continuous monitoring "
            "programs shall include authentication event logging and audit record review. "
            "Plan of action and milestones (POA&M) shall be updated for any gaps. "
            "Supply chain risk management for MFA token vendors must be assessed."
        ),
        url="https://www.federalregister.gov/documents/test/001",
        publication_date=datetime(2024, 6, 15),
        agencies=["CISA", "OMB"],
        title_meta=ExtractionMetadata(0.98, "api_field"),
        abstract_meta=ExtractionMetadata(0.95, "api_field"),
        full_text_meta=ExtractionMetadata(0.90, "api_field"),
    )


@pytest.fixture
def sample_doc_low_confidence():
    return PolicyDocument(
        id="FR-TEST-002",
        source=PolicySource.FEDERAL_REGISTER,
        doc_type=DocumentType.NOTICE,
        title="Notice of Proposed Rulemaking",
        abstract="",
        full_text="Technical standards update.",
        url="https://www.federalregister.gov/documents/test/002",
        publication_date=None,
        agencies=[],
        title_meta=ExtractionMetadata(0.60, "rss_field"),
        abstract_meta=ExtractionMetadata(0.30, "rss_field"),
        full_text_meta=ExtractionMetadata(0.35, "rss_field"),
    )


@pytest.fixture
def cisa_advisory_doc():
    return PolicyDocument(
        id="AA24-317A",
        source=PolicySource.CISA,
        doc_type=DocumentType.ADVISORY,
        title="Critical Vulnerability in Network Boundary Protection Devices",
        abstract=(
            "CISA warns of active exploitation of CVE-2024-99999 affecting firewall and "
            "boundary protection devices. Immediate patching is required. Malware protection "
            "and endpoint detection must be updated. Incident response teams should review "
            "audit logs for signs of exploitation. Flaw remediation procedures apply."
        ),
        full_text=(
            "CISA and FBI are aware of threat actors exploiting a critical vulnerability in "
            "widely deployed network devices. The vulnerability allows unauthenticated remote "
            "code execution. Affected organizations must apply patches immediately. "
            "Firewall configuration settings should be reviewed. "
            "Vulnerability scanning should be run against all boundary protection devices. "
            "Organizations should review their incident handling procedures and ensure "
            "incident reporting to CISA is completed within required timelines."
        ),
        url="https://www.cisa.gov/news-events/cybersecurity-advisories/aa24-317a",
        publication_date=datetime(2024, 11, 13),
        agencies=["CISA", "FBI"],
        title_meta=ExtractionMetadata(0.90, "rss_field"),
        abstract_meta=ExtractionMetadata(0.80, "html_scrape"),
        full_text_meta=ExtractionMetadata(0.80, "html_scrape"),
    )
