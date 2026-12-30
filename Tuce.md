# Tuce | Did the factory actually expand?

Tuce checks factory expansion claims against public filings. Start with the operator and the product. The answer shows what changed, where the numbers came from, and what still needs checking.

A buyer wants to know whether a supplier can take a larger order. An investor wants to test a sales forecast. A lender wants to know how a manufacturer will repay a loan. All three need to know whether the factory added capacity for the **specific product** they care about.

## One example: a loan application

A Chinese electronics company asks your Hong Kong bank to lend it $50 million. Here's the pitch:

> Our factory in Vietnam is expanding. We'll be able to sell more headphones next year, and we'll use the extra income to repay the loan.

Before you recommend the loan, you'd want to check one assumption: **What changed at that factory that would let it make more headphones?**

Checking the facts behind a deal is called *due diligence*. In this hypothetical case, the company publishes financial reports in Chinese and English. A local company it owns operates the factory under a Vietnamese name. Details about the equipment sit in a provincial government archive, inside an application for an environmental permit.

Why an environmental permit? To explain how much waste a factory might produce, the operator describes what it plans to make, how much, and which equipment it will use.

## Here's a real example we found

Luxshare is an electronics manufacturer listed in Hong Kong. Its [financial report, page 302](https://www.hkexnews.hk/listedco/listconews/sehk/2026/0824/2026082402021.pdf) lists the company it owns in Nghệ An, Vietnam. That company's [permit application, Table 1.18](https://datafiles.nghean.gov.vn/nan-ubnd/2916/steeringdocument/Bao_cao_cap_GPMT_luxD_1755746929-trang.pdf) describes two buildings at the same factory.

Look at building D9 alone and it seems like a big expansion. It went from 20 production lines to 30. A production line is a sequence of machines and workstations that make a product. Now look at both buildings:

| Headphone and audio component lines | Before | Revised plan |
|---|---:|---:|
| Workshop D4 | 10 | 0 |
| Workshop D9 | 20 | 30 |
| **Site total** | **30** | **30** |

**The ten lines moved from D4 to D9.** It's like moving ten servers from Singapore to Hong Kong. The Hong Kong dashboard shows 50% growth, but you still own 30 servers.

Here's the part that makes this useful. Table 1.1 shows that the factory's total planned production capacity went up across all products, while the figure for headphones and audio components stayed at 12 million units per year. The factory could expand without increasing its capacity to make the product our hypothetical loan depends on.

The loan story is fictional. Luxshare's filing openly describes the move. The line count covers the buildings listed in the table. The HKEX subsidiary name matches the operator by name only; the report does not give a Vietnamese company identifier.

## What can we check today?

In the [workspace](README.md#analyst-workspace), enter **Luxshare** and **Headphones**. The Vietnamese application shows 12 million units a year in both columns on PDF page 14. Select either figure to inspect the row. The original site map and production diagram help identify the facility and process.

The [detailed CLI report](README.md#run) uses reviewed excerpts to explain the D4/D9 transfer. That analysis is separate from the workspace’s annual comparison. Together, the two checks support this answer:

> **What we found:** The revised plan keeps annual headphone and audio component capacity at 12 million units. Ten lines changed buildings.
>
> **What we still don't know:** How many units the factory actually makes. It could increase output by running existing lines for more hours.
>
> **What to ask next:** Request last year's monthly production figures and the proposed shift schedule. Those would help show whether there's room to fill more orders with the existing equipment.

For a buyer, the next question might be how much of that capacity is already committed to other orders. An investor might ask for monthly shipments by product.

## Where we start

The workspace searches Nghệ An’s public environmental permit archive and a small catalog of previously identified filings. It presents findings in English, Traditional Chinese or Simplified Chinese and keeps Vietnamese quotes alongside the figures. It cannot yet discover factories across Vietnam or automatically confirm ownership from a brand name.

The [challenge entry](plans/03-submission.md) uses the lending example. The [evaluation](plans/02-evaluation.md) also covers a microphone manufacturer and a footwear factory.

The next test is to use an unfamiliar company from a real decision. **How did you check the last expansion claim you saw, and would this evidence have changed what you asked for?**
