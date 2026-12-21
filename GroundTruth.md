# GroundTruth | How does a bank check what's happening at a factory overseas?

I have an idea for the [Hong Kong AI Agents Challenge](https://www.cyberport.hk/file/news/hong-kong-ai-agent-challenge-agents-in-actions/). We could build an AI research assistant that helps banks check whether a factory in Vietnam can make as much as a company expects to sell.

## Imagine you're the person at the bank reviewing a loan

A Chinese electronics company asks your Hong Kong bank to lend it $50 million. Here's the pitch:

> Our factory in Vietnam is expanding. We'll be able to sell more headphones next year, and we'll use the extra income to repay the loan.

Before you recommend the loan, you'd want to check one assumption: **What changed at that factory that would let it make more headphones?**

Checking the facts behind a deal is called *due diligence*. In this hypothetical case, the company publishes financial reports in Chinese and English. A local company it owns operates the factory under a Vietnamese name. Details about the equipment sit in a provincial government archive, inside an application for an environmental permit.

Why an environmental permit? To explain how much waste a factory might produce, the operator describes what it plans to make, how much, and which equipment it will use. That's useful evidence for a banker who knows where to look.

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

The loan story is fictional. Luxshare's filing openly describes the move. We picked it because we can check the answer ourselves.

## What would the banker actually see?

They'd type: *“Did Luxshare's Nghệ An factory expand headphone production capacity?”*

GroundTruth would find the local company, look up its filings, compare the plans, and follow clues across documents. For example, if it found ten extra lines in D9, it would check whether those lines came from elsewhere. It would return a short answer in English or Chinese, with links to the exact rows in the Vietnamese documents:

> **What we found:** The revised plan keeps annual headphone and audio component capacity at 12 million units. Ten lines changed buildings.
>
> **What we still don't know:** How many units the factory actually makes. It could increase output by running existing lines for more hours.
>
> **What to ask next:** Request last year's monthly production figures and the proposed shift schedule. Those would help show whether there's room to fill more orders with the existing equipment.

That's what a bank might pay for: less time hunting through records and a better question to ask before lending money.

## Why I think we could build this

We can read the Vietnamese sources ourselves and spot when the AI misunderstands them. A lot of the engineering is familiar backend work: matching names to company IDs, tracking changes between document versions, and making sure a transfer doesn't get counted as a purchase.

For the competition, we'd start with electronics factories in Vietnam. The Finance & Business track specifically asks for an agent that checks multiple sources and recommends what a bank should investigate next.

Longer term, a bank could follow every factory behind its loans and get an alert when a new filing changes something it relied on. That gives us a reason to keep the records up to date and the bank a reason to subscribe.

The first thing I'd want to learn from a banker is simple: **The last time you reviewed an overseas factory expansion, how did you check the numbers, and what was hardest to verify?**
