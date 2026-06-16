"""Throughput test for the Kaggle-T4 qwen2.5:14b tunnel using realistic
summary-style requests (the actual ingest summary prompt)."""
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.rag.ingest import SUMMARY_SYSTEM  # noqa: E402

URL = "https://into-eleven-printable-quote.trycloudflare.com/api/chat"
MODEL = "qwen2.5:14b"

SAMPLES = [
    ("Section 16", "Every registered person shall, subject to conditions, be entitled to take credit of input tax charged on supplies of goods or services used in the course or furtherance of business. Conditions: possession of tax invoice, receipt of goods/services, tax actually paid to government, and furnishing of return under section 39. Recipient must pay supplier within 180 days or reverse the credit."),
    ("Section 17", "Where goods or services are used partly for business and partly for other purposes, credit is restricted to the business portion. Input tax credit is blocked on motor vehicles for transport of persons (with exceptions), food and beverages, health services, membership of clubs, and goods lost/stolen/destroyed."),
    ("Section 50", "Every person liable to pay tax who fails to pay shall pay interest at the notified rate not exceeding eighteen per cent. Interest on input tax credit wrongly availed and utilised is payable. Interest is calculated on the net cash tax liability."),
    ("Rule 138", "Every registered person who causes movement of goods of consignment value exceeding fifty thousand rupees shall furnish information in Part A of FORM GST EWB-01 before commencement of movement. E-way bill validity: one day for every 200 km."),
    ("Section 73", "Where it appears that tax has not been paid or short paid or input tax credit wrongly availed for reasons other than fraud, the proper officer shall serve a notice requiring the person to show cause. Time limit for order is three years from the due date of annual return."),
    ("Section 29", "The proper officer may cancel registration where a registered person has not furnished returns for a continuous period of six months, or has not commenced business within six months of voluntary registration, or registration was obtained by fraud."),
]


def one(title, text):
    t = time.time()
    r = requests.post(URL, json={
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SUMMARY_SYSTEM},
            {"role": "user", "content": f"{title}\n\n{text}"},
        ],
        "stream": False,
        "options": {"temperature": 0.1},
    }, timeout=300)
    dt = time.time() - t
    out = r.json()["message"]["content"]
    return title, dt, out


print(f"=== SEQUENTIAL ({len(SAMPLES)} requests) ===")
seq_t = time.time()
times = []
for title, text in SAMPLES:
    tt, dt, out = one(title, text)
    times.append(dt)
    print(f"  {tt:12} {dt:5.1f}s  {out[:80].strip()}...")
seq_total = time.time() - seq_t
print(f"  total={seq_total:.1f}s  avg={sum(times)/len(times):.1f}s/req")

print(f"\n=== CONCURRENT x3 ({len(SAMPLES)} requests, 3 workers) ===")
con_t = time.time()
with ThreadPoolExecutor(max_workers=3) as ex:
    res = list(ex.map(lambda s: one(*s), SAMPLES))
con_total = time.time() - con_t
print(f"  total={con_total:.1f}s  avg={sum(d for _, d, _ in res)/len(res):.1f}s/req")

print(f"\nspeedup concurrent vs sequential: {seq_total/con_total:.2f}x")
print(f"\nProjected for 1218 chunks @ best rate: "
      f"{1218 * min(sum(times)/len(times), sum(d for _,d,_ in res)/len(res)) / max(1, con_total/seq_total*3 if con_total<seq_total else 1) / 60:.0f} min (rough)")
