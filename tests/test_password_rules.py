# Unit test: ang fixed PNP password ay sinusuri ayon sa patakaran ng pnpclearance.ph.
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pnp_encoder as pe

assert pe.password_problems("Abcdefgh12!x") == []
assert "12-50 characters" in pe.password_problems("Short1!a")
assert "may special character" in pe.password_problems("Abcdefgh1234")
assert "may uppercase" in pe.password_problems("abcdefgh12!x")
assert pe.password_problems(pe.OFFICE_PNP_PASSWORD) == [], "dapat pasado ang universal password ng office"
print("PASS test_password_rules")
