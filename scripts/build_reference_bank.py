"""Writes data/knowledge_base/reference_questions.jsonl.

The reference bank is a small, hand-verified set of original CAT-style
questions.  It is used for (1) few-shot exemplars in LLM prompts,
(2) duplicate / near-duplicate detection, and (3) calibrating the
difficulty classifier.  Every item was solved by hand and is re-checked in
tests/test_reference_bank.py.
"""
import json, pathlib

def mcq(id, section, topic, difficulty, stem, opts, ans, expl, concepts, context=None, qtype="MCQ"):
    return dict(id=id, section=section, topic=topic, subtopic="", difficulty=difficulty,
                question_type=qtype, stem=stem, options=dict(zip("ABCD", opts)) if opts else {},
                answer=ans, explanation=expl, concepts=concepts, context=context,
                generator="reference")

R = [
 mcq("REF-QA-01","QA","Time & Work","easy","A can finish a job in 12 days and B can finish it in 18 days. In how many days will they finish it working together?",
     ["7.2","15","6","8"],"A","Step 1: A's rate = 1/12, B's rate = 1/18.\nStep 2: Combined rate = 1/12 + 1/18 = 5/36.\nStep 3: Time = 36/5 = 7.2 days.",["QA-TW-01"]),
 mcq("REF-QA-02","QA","Time & Work","medium","A can do a piece of work in 20 days and B in 30 days. They work together for 6 days, after which A leaves. In how many more days will B finish the remaining work?",
     ["12","15","18","10"],"B","Step 1: Combined rate = 1/20 + 1/30 = 1/12.\nStep 2: Work done in 6 days = 6/12 = 1/2.\nStep 3: Remaining 1/2 is done by B at 1/30 per day, so 15 days.",["QA-TW-02"]),
 mcq("REF-QA-03","QA","Time & Work","hard","Pipe P fills a tank in 10 hours and pipe Q in 15 hours. A leak can empty the full tank in 20 hours. If both pipes are opened together with the leak present, how long will the empty tank take to fill?",
     ["60/7 hours","6 hours","12 hours","45/4 hours"],"A","Step 1: Inlet rates are 1/10 and 1/15; the leak's rate is -1/20.\nStep 2: Net rate = 1/10 + 1/15 - 1/20 = 7/60.\nStep 3: Time = 60/7 hours, about 8.57 hours.",["QA-TW-03"]),
 mcq("REF-QA-04","QA","Profit & Loss","easy","An article costing Rs. 400 is marked 25% above cost and sold at a 10% discount. What is the profit percentage?",
     ["15%","12.5%","10%","13.5%"],"B","Step 1: Marked price = 400 x 1.25 = 500.\nStep 2: Selling price = 500 x 0.9 = 450.\nStep 3: Profit% = 50/400 x 100 = 12.5%.",["QA-PL-01"]),
 mcq("REF-QA-05","QA","Percentages","medium","The price of a commodity is increased by 20% and then decreased by 20%. What is the net percentage change?",
     ["No change","4% increase","4% decrease","2% decrease"],"C","Step 1: Net change = x + y + xy/100 with x = 20, y = -20.\nStep 2: 20 - 20 - 400/100 = -4.\nStep 3: So the price falls by 4%.",["QA-PL-02"]),
 mcq("REF-QA-06","QA","Simple & Compound Interest","medium","What is the difference between compound interest and simple interest on Rs. 5000 for 2 years at 10% per annum?",
     ["Rs. 25","Rs. 100","Rs. 50","Rs. 75"],"C","Step 1: For 2 years CI - SI = P (r/100)^2.\nStep 2: 5000 x (0.1)^2 = 50.",["QA-SI-02"]),
 mcq("REF-QA-07","QA","Simple & Compound Interest","hard","Find the difference between compound interest and simple interest on Rs. 8000 for 3 years at 5% per annum.",
     ["Rs. 61","Rs. 60","Rs. 20","Rs. 63.05"],"A","Step 1: For 3 years CI - SI = P (r/100)^2 (3 + r/100).\nStep 2: 8000 x 0.0025 x 3.05 = 61.\nStep 3: Check: CI = 8000 x 1.157625 - 8000 = 1261; SI = 1200; difference 61.",["QA-SI-02","QA-SI-01"]),
 mcq("REF-QA-08","QA","Time, Speed & Distance","easy","Two trains of lengths 150 m and 100 m run in opposite directions at 50 km/h and 40 km/h. How long do they take to cross each other?",
     ["10 seconds","20 seconds","12.5 seconds","25 seconds"],"A","Step 1: Relative speed = 90 km/h = 90 x 5/18 = 25 m/s.\nStep 2: Distance = 150 + 100 = 250 m.\nStep 3: Time = 250/25 = 10 seconds.",["QA-TSD-01"]),
 mcq("REF-QA-09","QA","Time, Speed & Distance","medium","A boat goes downstream at 18 km/h and upstream at 12 km/h. What is the speed of the stream?",
     ["6 km/h","3 km/h","15 km/h","4 km/h"],"B","Step 1: Stream speed = (downstream - upstream)/2.\nStep 2: (18 - 12)/2 = 3 km/h.",["QA-TSD-02"]),
 mcq("REF-QA-10","QA","Time, Speed & Distance","easy","A car covers two equal distances at 40 km/h and 60 km/h. What is its average speed for the whole journey?",
     ["50 km/h","48 km/h","45 km/h","52 km/h"],"B","Step 1: For equal distances the average speed is the harmonic mean 2xy/(x+y).\nStep 2: 2 x 40 x 60 / 100 = 48 km/h.",["QA-TSD-03"]),
 mcq("REF-QA-11","QA","Mixtures & Alligation","medium","A vessel contains 40 litres of milk. 4 litres are removed and replaced by water, and this is done once more. How much milk remains?",
     ["32 litres","32.4 litres","36 litres","34.2 litres"],"B","Step 1: Milk left = V (1 - x/V)^n.\nStep 2: 40 x (1 - 4/40)^2 = 40 x 0.81 = 32.4 litres.",["QA-MIX-01"]),
 mcq("REF-QA-12","QA","Number System","medium","How many positive divisors does 360 have?",
     ["18","20","24","36"],"C","Step 1: 360 = 2^3 x 3^2 x 5.\nStep 2: Number of divisors = (3+1)(2+1)(1+1) = 24.",["QA-NS-01"]),
 mcq("REF-QA-13","QA","Number System","hard","What is the remainder when 7^100 is divided by 13?",
     ["1","3","9","12"],"C","Step 1: gcd(7, 13) = 1 and phi(13) = 12, so 7^12 leaves remainder 1.\nStep 2: 100 = 12 x 8 + 4, so 7^100 leaves the same remainder as 7^4.\nStep 3: 7^4 = 2401 = 13 x 184 + 9, so the remainder is 9.",["QA-NS-02"]),
 mcq("REF-QA-14","QA","Algebra","medium","If alpha and beta are the roots of x^2 - 7x + 10 = 0, what is alpha^2 + beta^2?",
     ["29","49","39","69"],"A","Step 1: alpha + beta = 7 and alpha beta = 10.\nStep 2: alpha^2 + beta^2 = 7^2 - 2 x 10 = 29.",["QA-ALG-01"]),
 mcq("REF-QA-15","QA","Geometry","easy","What is the inradius of a right triangle with legs 6 cm and 8 cm?",
     ["2 cm","3 cm","4 cm","5 cm"],"A","Step 1: Hypotenuse = 10.\nStep 2: r = (a + b - c)/2 = (6 + 8 - 10)/2 = 2 cm.",["QA-GEO-01"]),
 mcq("REF-QA-16","QA","Permutations & Combinations","medium","In how many distinct ways can the letters of the word BANANA be arranged?",
     ["720","120","60","180"],"C","Step 1: 6 letters with A repeated 3 times and N twice.\nStep 2: 6!/(3! 2!) = 720/12 = 60.",["QA-PC-01"]),
 mcq("REF-QA-17","QA","Permutations & Combinations","hard","A committee of 4 is chosen from 5 men and 4 women. In how many ways can it be chosen if it must contain at least one woman?",
     ["126","121","120","100"],"B","Step 1: Total selections = C(9,4) = 126.\nStep 2: Selections with no woman = C(5,4) = 5.\nStep 3: At least one woman = 126 - 5 = 121.",["QA-PC-02"]),
 mcq("REF-QA-18","QA","Probability","easy","Two fair dice are thrown. What is the probability that the sum is 8?",
     ["1/6","5/36","1/9","7/36"],"B","Step 1: Total outcomes = 36.\nStep 2: Sum 8 occurs as (2,6),(3,5),(4,4),(5,3),(6,2): 5 ways.\nStep 3: Probability = 5/36.",["QA-PROB-01"]),
 mcq("REF-QA-19","QA","Progressions","medium","The first term of an AP is 3 and the common difference is 4. How many terms must be added to get a sum of 210?",
     None,"10","Step 1: S = n/2 (2 x 3 + (n-1) 4) = n(2n + 1).\nStep 2: 2n^2 + n - 210 = 0 gives n = 10 (the other root is negative).",["QA-PROG-01"],qtype="TITA"),
 mcq("REF-QA-20","QA","Averages","easy","The average of 10 numbers is 25. When one number, 30, is replaced by x, the average becomes 26. Find x.",
     None,"40","Step 1: The sum rises by 10 x 1 = 10.\nStep 2: x = 30 + 10 = 40.",["QA-AVG-01"],qtype="TITA"),
 mcq("REF-QA-21","QA","Permutations & Combinations","hard","In how many arrangements of the letters of ARRANGE are the two R's not together?",
     ["1260","900","360","720"],"B","Step 1: Total arrangements = 7!/(2! 2!) = 1260.\nStep 2: Treat RR as one block: 6!/2! = 360 arrangements.\nStep 3: R's not together = 1260 - 360 = 900.",["QA-PC-01"]),
 mcq("REF-QA-22","QA","Algebra","hard","If alpha and beta are the roots of x^2 - 5x + 3 = 0, find alpha^3 + beta^3.",
     ["80","125","110","98"],"A","Step 1: alpha + beta = 5, alpha beta = 3.\nStep 2: alpha^3 + beta^3 = p^3 - 3pq = 125 - 45 = 80.",["QA-ALG-01"]),
 mcq("REF-DILR-01","DILR","Linear Arrangement","medium","Who sits at the end opposite to A?",
     ["B","C","D","E"],"C","Step 1: C is in seat 3, so B is in seat 4.\nStep 2: A is at an end and to the left of D, so A is in seat 1.\nStep 3: D and E take seats 2 and 5; D cannot be next to A, so D is in seat 5 and E in seat 2.\nStep 4: The end opposite A is seat 5, occupied by D.",["DILR-ARR-01"],
     context="Five friends A, B, C, D and E sit in a row of five seats numbered 1 to 5 from left to right, all facing north. C sits in seat 3. B sits immediately to the right of C. A sits at one of the ends and to the left of D. D does not sit next to A."),
 mcq("REF-DILR-02","DILR","Data Interpretation","medium","By what percentage did revenue grow from 2022 to 2023?",
     ["30%","25%","20%","16.7%"],"C","Step 1: Growth = (180 - 150)/150 x 100.\nStep 2: = 20%.",["DILR-DI-01"],
     context="Annual revenue of a firm (Rs. crore): 2021: 120, 2022: 150, 2023: 180."),
 mcq("REF-DILR-03","DILR","Data Interpretation","easy","What share of total sales came from the North region?",
     ["30%","50%","20%","25%"],"B","Step 1: Total = 30 + 50 + 20 = 100.\nStep 2: Share = 50/100 = 50%.",["DILR-DI-01"],
     context="Sales by region (units): East 30, North 50, South 20."),
 mcq("REF-VARC-01","VARC","Para-jumble","medium","The four sentences below, labelled 1 to 4, form a coherent paragraph when arranged correctly. Enter the correct sequence of numbers.",
     None,"3142","Step 1: Sentence 3 introduces the subject (cities planting trees) with no backward reference.\nStep 2: Sentence 1 gives the reason (cooling). Sentence 4 begins with 'However', qualifying the benefit, and sentence 2 concludes with what planners must therefore do.",["VARC-PJ-01"],
     context="1. Trees cool streets by shading surfaces and releasing water vapour.\n2. Planners must therefore budget for maintenance, not just planting.\n3. Many cities have launched large tree-planting drives in the past decade.\n4. However, young trees deliver these benefits only if they survive their first summers.",qtype="TITA"),
 mcq("REF-VARC-02","VARC","Odd Sentence Out","medium","Five sentences related to a topic are given below. Four of them form a coherent paragraph. Identify the odd one out and enter its number.",
     None,"4","Step 1: Sentences 1, 2, 3 and 5 discuss how honeybees communicate the location of food through the waggle dance.\nStep 2: Sentence 4 is about honey prices, which does not continue that thread.",["VARC-OO-01"],
     context="1. A forager bee that finds a rich patch of flowers returns to the hive and performs a waggle dance.\n2. The angle of the dance relative to vertical encodes the direction of the food relative to the sun.\n3. The duration of the waggle run tells other bees how far away the flowers are.\n4. Honey prices have risen sharply because of falling production in several countries.\n5. Recruits that follow the dance can then fly almost directly to the source.",qtype="TITA"),
]
# every explanation ends with an explicit 'Answer:' line, like generated items
for r in R:
    key = f"{r['options'][r['answer']]} (option {r['answer']})" if r["options"] else r["answer"]
    r["explanation"] += f"\nAnswer: {key}"
out = pathlib.Path(__file__).resolve().parents[1] / "data/knowledge_base/reference_questions.jsonl"
with open(out, "w") as f:
    for r in R:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
print(f"wrote {len(R)} reference questions to {out}")
