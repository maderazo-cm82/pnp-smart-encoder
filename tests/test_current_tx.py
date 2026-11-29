# Unit test: ang Reference # ay galing lang sa transaction na hindi pa lumilipas ang appointment.
import sys
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pnp_encoder as pe

text = """Transaction # 1 PENDING Reference # : 2026112700NEW Payment Channel : GCash
Amount To Pay : P 120.00 Appointment Date : Dec 02, 2026 / 8:00 AM to 12:00 PM
Transaction # 2 PAID Reference # : 2025010100OLD Payment Channel : LandBank
Amount To Pay : P 120.00 Appointment Date : Jan 05, 2025 / 1:00 PM to 5:00 PM"""
txs = pe.parse_transactions(text)
assert [t["reference"] for t in txs] == ["2026112700NEW", "2025010100OLD"], txs

today = date(2026, 11, 29)
assert [t["reference"] for t in pe.current_transactions(txs, today)] == ["2026112700NEW"]
# Lumang transaction lang (walang bagong appointment): walang mapipili
assert pe.current_transactions(txs[1:], today) == []
# Kahit nasa itaas ang luma, ang bago pa rin ang mapipili
assert [t["reference"] for t in pe.current_transactions(list(reversed(txs)), today)] == ["2026112700NEW"]
# Appointment ngayong araw ay kasama
assert pe.current_transactions([{"reference": "X", "appointment": "Nov 29, 2026 / 8:00 AM"}], today)
print("PASS test_current_tx")
