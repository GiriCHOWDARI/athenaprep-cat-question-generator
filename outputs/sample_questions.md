# Generated CAT questions (sample dataset)

39 items. Each item lists the validator's verdict. Machine-readable version: `generated_questions.json`.

## QA

### QA-01 - QA / Time & Work (combined work) - easy

**Q.** A can complete a task in 15 days and B can complete the same task in 10 days. Working together, in how many days will they complete the task?

- **A.** 6 days
- **B.** 8 days
- **C.** 25 days
- **D.** 5 days

**Answer:** A (6 days)

**Explanation:**

```
Step 1: A's one-day work = 1/15; B's one-day work = 1/10.
Step 2: Together they do 1/15 + 1/10 = 1/6 of the task per day.
Step 3: Time = 1 / (1/6) = 6 days.
Why not the others: C (25 days) - added the times; D (5 days) - subtracted the times.
Answer: 6 days (option A)
```

*Generator:* `template:quant` · *Concepts:* QA-TW-01
*Validator verdict:* **accept** · predicted difficulty: easy

---

### QA-02 - QA / Time & Work (pipes with leak) - hard

**Q.** Pipe P can fill an empty tank in 8 hours and pipe Q in 12 hours. A leak at the bottom can empty the full tank in 16 hours. If P and Q are opened together while the leak is active, how many hours will it take to fill the empty tank?

- **A.** 10 hours
- **B.** 4.8 hours
- **C.** 48/13 hours
- **D.** 48/7 hours

**Answer:** D (48/7 hours)

**Explanation:**

```
Step 1: Filling rates: P = 1/8, Q = 1/12 per hour; leak = -1/16 per hour.
Step 2: Net rate = 1/8 + 1/12 - 1/16 = 7/48 of the tank per hour.
Step 3: Time = 1 / (7/48) = 48/7 hours.
Step 4: Trap: adding the leak's rate instead of subtracting it.
Why not the others: A (10 hours) - averaged the pipe times; B (4.8 hours) - ignored the leak; C (48/13 hours) - added the leak's rate.
Answer: 48/7 hours (option D)
```

*Generator:* `template:quant` · *Concepts:* QA-TW-03
*Validator verdict:* **review** · predicted difficulty: hard · flags: duplicate: near_duplicate of REF-QA-03 (similarity 0.79)

---

### QA-03 - QA / Profit & Loss (successive discounts) - medium

**Q.** After two successive discounts of 20% and 25% on the marked price, an article is sold for Rs. 720, which gives the seller a profit of 20%. What is the marked price of the article?

- **A.** Rs. 600
- **B.** Rs. 1500
- **C.** Rs. 870
- **D.** Rs. 1200

**Answer:** D (Rs. 1200)

**Explanation:**

```
Step 1: Successive discounts multiply: SP = MP x 0.8 x 0.75.
Step 2: MP = 720 / (0.6) = 1200.
Step 3: (The cost price, 720 / 1.2 = 600, is not needed: the profit figure is a distractor.)
Why not the others: A (Rs. 600) - returned the cost price; C (Rs. 870) - applied discounts to cost.
Answer: Rs. 1200 (option D)
```

*Generator:* `template:quant` · *Concepts:* QA-PL-01, QA-PL-02
*Validator verdict:* **accept** · predicted difficulty: hard

---

### QA-04 - QA / Profit & Loss (false weights) - hard

**Q.** A dishonest dealer claims to sell his goods at a 20% loss on cost price, but he uses a weight of 750 g in place of 1 kg. What is his actual profit percentage?

- **A.** 100/3%
- **B.** 5%
- **C.** 40/3%
- **D.** 20/3%

**Answer:** D (20/3%)

**Explanation:**

```
Step 1: For every 1000 g he charges for, he hands over only 750 g.
Step 2: Revenue for the 750 g he gives = 0.8 x cost of 1000 g.
Step 3: Profit% = (0.8 x 1000/750 - 1) x 100 = 20/3%.
Step 4: Trap: subtracting the loss from the weight gain directly.
Why not the others: A (100/3%) - ignored the declared loss; B (5%) - used grams as percentage of 1000 and subtracted; C (40/3%) - subtracted the percentages.
Answer: 20/3% (option D)
```

*Generator:* `template:quant` · *Concepts:* QA-PL-01, QA-PL-02
*Validator verdict:* **accept** · predicted difficulty: hard

---

### QA-05 - QA / Simple & Compound Interest (CI - SI over 3 years) - hard

**Q.** Find the difference between the compound interest (compounded annually) and the simple interest on Rs. 20000 for 3 years at 15% per annum.

- **A.** Rs. 1417.5
- **B.** Rs. 450
- **C.** Rs. 1350
- **D.** Rs. 67.5

**Answer:** A (Rs. 1417.5)

**Explanation:**

```
Step 1: For 3 years, CI - SI = P (r/100)^2 (3 + r/100).
Step 2: = 20000 x (0.15)^2 x 3.15 = 1417.5.
Step 3: Trap: using the 2-year shortcut P (r/100)^2, or multiplying it by 3 without the cube term.
Why not the others: B (Rs. 450) - used the 2-year formula; C (Rs. 1350) - dropped the cube term; D (Rs. 67.5) - used only the cube term.
Answer: Rs. 1417.5 (option A)
```

*Generator:* `template:quant` · *Concepts:* QA-SI-02, QA-SI-01
*Validator verdict:* **review** · predicted difficulty: hard · flags: duplicate: near_duplicate of REF-QA-07 (similarity 0.80); duplicate: near_duplicate of REF-QA-06 (similarity 0.73)

---

### QA-06 - QA / Time, Speed & Distance (overtaking, same direction) - medium

**Q.** A train 180 m long running at 80 km/h overtakes another train 120 m long running at 62 km/h in the same direction on a parallel track. How many seconds does the overtaking take?

- **A.** 36 seconds
- **B.** 45 seconds
- **C.** 75 seconds
- **D.** 60 seconds

**Answer:** D (60 seconds)

**Explanation:**

```
Step 1: Relative speed (same direction) = 80 - 62 = 18 km/h = 18 x 5/18 = 5 m/s.
Step 2: Distance = 180 + 120 = 300 m.
Step 3: Time = 300 / 5 = 60 seconds.
Why not the others: A (36 seconds) - used only the faster train's length.
Answer: 60 seconds (option D)
```

*Generator:* `template:quant` · *Concepts:* QA-TSD-01
*Validator verdict:* **accept** · predicted difficulty: medium

---

### QA-07 - QA / Time, Speed & Distance (pole and platform) - hard

**Q.** A train crosses a signal pole in 15 seconds and a platform 200 m long in 25 seconds, running at a constant speed. What is the length of the train?

- **A.** 300 m
- **B.** 120 m
- **C.** 400 m
- **D.** 500 m

**Answer:** A (300 m)

**Explanation:**

```
Step 1: Crossing the pole covers L metres in 15 s; the platform covers L + 200 metres in 25 s.
Step 2: The extra 200 m take 25 - 15 = 10 s, so speed = 200 / 10 = 20 m/s.
Step 3: Train length L = 20 x 15 = 300 m.
Why not the others: B (120 m) - scaled the platform by the time ratio; C (400 m) - averaged lengths; D (500 m) - multiplied by the platform time.
Answer: 300 m (option A)
```

*Generator:* `template:quant` · *Concepts:* QA-TSD-01
*Validator verdict:* **accept** · predicted difficulty: hard

---

### QA-08 - QA / Time, Speed & Distance (harmonic mean) - easy

**Q.** A cyclist covers two equal halves of a journey at 45 km/h and 90 km/h respectively. What is the average speed for the whole journey?

- **A.** 75 km/h
- **B.** 60 km/h
- **C.** 30 km/h
- **D.** 45 km/h

**Answer:** B (60 km/h)

**Explanation:**

```
Step 1: For equal distances, average speed = 2xy / (x + y), the harmonic mean.
Step 2: = 2 x 45 x 90 / (45 + 90) = 60 km/h.
Step 3: Trap: the arithmetic mean overstates the average because more time is spent at the lower speed.
Why not the others: C (30 km/h) - forgot the factor 2; D (45 km/h) - took the difference.
Answer: 60 km/h (option B)
```

*Generator:* `template:quant` · *Concepts:* QA-TSD-03
*Validator verdict:* **review** · predicted difficulty: easy · flags: duplicate: near_duplicate of REF-QA-10 (similarity 0.77)

---

### QA-09 - QA / Mixtures & Alligation (replacement) - medium

**Q.** A vessel contains 40 litres of pure milk. 8 litres of milk are taken out and replaced with water, and the process is repeated once more. How many litres of milk are now in the vessel?

- **A.** 25.6 litres
- **B.** 24 litres
- **C.** 20.48 litres
- **D.** 32 litres

**Answer:** A (25.6 litres)

**Explanation:**

```
Step 1: Milk left = V (1 - x/V)^n with V = 40, x = 8, n = 2.
Step 2: = 40 x (0.8)^2 = 25.6 litres.
Why not the others: B (24 litres) - subtracted the drawn quantity each time; C (20.48 litres) - applied one extra replacement; D (32 litres) - applied only one replacement.
Answer: 25.6 litres (option A)
```

*Generator:* `template:quant` · *Concepts:* QA-MIX-01
*Validator verdict:* **accept** · predicted difficulty: medium

---

### QA-10 - QA / Number System (square divisors) - hard

**Q.** How many divisors of 7200 are perfect squares? (Type in your answer.)

**Answer:** 12

**Explanation:**

```
Step 1: 7200 = 2^5 x 3^2 x 5^2.
Step 2: A square divisor uses each prime with an even exponent: floor(e/2) + 1 choices per prime.
Step 3: Choices: (2+1) x (1+1) x (1+1) = 12.
Answer: 12
```

*Generator:* `template:quant` · *Concepts:* QA-NS-01
*Validator verdict:* **accept** · predicted difficulty: hard

---

### QA-11 - QA / Number System (power remainders) - medium

**Q.** What is the remainder when 6^85 is divided by 11?

- **A.** 1
- **B.** 4
- **C.** 10
- **D.** 5

**Answer:** C (10)

**Explanation:**

```
Step 1: 11 is prime and gcd(6, 11) = 1, so by Fermat/Euler 6^10 leaves remainder 1 modulo 11.
Step 2: 85 = 10 x 8 + 5, so 6^85 leaves the same remainder as 6^5.
Step 3: 6^5 = 7776 and 7776 mod 11 = 10.
Why not the others: A (1) - assumed the cycle ends at this exponent; B (4) - reduced the exponent modulo m instead of phi(m).
Answer: 10 (option C)
```

*Generator:* `template:quant` · *Concepts:* QA-NS-02
*Validator verdict:* **review** · predicted difficulty: hard · flags: duplicate: isomorphic_clone of REF-QA-13 (similarity 1.00)

---

### QA-12 - QA / Algebra (sum of squares of roots) - easy

**Q.** If alpha and beta are the roots of x^2 - 8x + 15 = 0, find the value of alpha^2 + beta^2.

- **A.** 94
- **B.** 64
- **C.** 49
- **D.** 34

**Answer:** D (34)

**Explanation:**

```
Step 1: alpha + beta = 8 and alpha beta = 15.
Step 2: alpha^2 + beta^2 = (alpha + beta)^2 - 2 alpha beta = 8^2 - 2 x 15 = 34.
Why not the others: A (94) - added 2q; B (64) - forgot the -2q term; C (49) - subtracted q only once.
Answer: 34 (option D)
```

*Generator:* `template:quant` · *Concepts:* QA-ALG-01
*Validator verdict:* **review** · predicted difficulty: easy · flags: duplicate: near_duplicate of REF-QA-14 (similarity 0.76); duplicate: isomorphic_clone of REF-QA-22 (similarity 0.97)

---

### QA-13 - QA / Geometry (altitude on hypotenuse) - hard

**Q.** The sides of a triangle are 8 cm, 15 cm and 17 cm. What is the length of the altitude drawn to the longest side?

- **A.** 60/17 cm
- **B.** 120/17 cm
- **C.** 8.5 cm
- **D.** 11.5 cm

**Answer:** B (120/17 cm)

**Explanation:**

```
Step 1: 8^2 + 15^2 = 289 = 17^2, so the triangle is right-angled with hypotenuse 17.
Step 2: Area = 8 x 15 / 2 = 60 sq cm.
Step 3: Altitude to the hypotenuse = 2 x area / 17 = 120/17 cm.
Why not the others: A (60/17 cm) - forgot to double the area; C (8.5 cm) - used the circumradius; D (11.5 cm) - averaged the legs.
Answer: 120/17 cm (option B)
```

*Generator:* `template:quant` · *Concepts:* QA-GEO-01, QA-GEO-02
*Validator verdict:* **accept** · predicted difficulty: hard

---

### QA-14 - QA / Permutations & Combinations (vowels together) - medium

**Q.** In how many arrangements of the letters of the word SQUARE do all the vowels come together?

- **A.** 720
- **B.** 24
- **C.** 36
- **D.** 144

**Answer:** D (144)

**Explanation:**

```
Step 1: Vowels UAE form one block, so we arrange 3 consonants + 1 block = 4 units: 4! = 24.
Step 2: Vowels inside the block can be arranged in 3! = 6 ways.
Step 3: Total = 24 x 6 = 144.
Why not the others: A (720) - counted all arrangements; B (24) - forgot internal vowel arrangements; C (36) - forgot to count the block as a unit.
Answer: 144 (option D)
```

*Generator:* `template:quant` · *Concepts:* QA-PC-01
*Validator verdict:* **accept** · predicted difficulty: medium

---

### QA-15 - QA / Permutations & Combinations (restricted committee) - hard

**Q.** A committee of 4 is to be formed from 6 men and 5 women so that it has at least two women. One particular man, Ravi, refuses to serve on the committee if one particular woman, Meera, is on it. In how many ways can the committee be formed?

- **A.** 189
- **B.** 179
- **C.** 26
- **D.** 215

**Answer:** A (189)

**Explanation:**

```
Step 1: Committees with at least two women = sum over k >= 2 of C(6, 4-k) x C(5, k) = 215.
Step 2: Committees containing both Ravi and Meera with at least two women: fix both, then choose k-1 more women from 4 and the rest of the men from 5: 26.
Step 3: Valid committees = 215 - 26 = 189.
Why not the others: B (179) - removed Ravi+Meera teams without the two-women condition; C (26) - counted only the forbidden teams; D (215) - ignored the restriction.
Answer: 189 (option A)
```

*Generator:* `template:quant` · *Concepts:* QA-PC-02
*Validator verdict:* **accept** · predicted difficulty: hard

---

### QA-16 - QA / Probability (sum of two dice) - easy

**Q.** Two fair six-sided dice are rolled. What is the probability that the sum of the numbers shown is 9?

- **A.** 4/21
- **B.** 1/9
- **C.** 5/36
- **D.** 1/11

**Answer:** B (1/9)

**Explanation:**

```
Step 1: There are 6 x 6 = 36 equally likely ordered outcomes.
Step 2: Sum 9 occurs in 6 - |9 - 7| = 4 ways.
Step 3: Probability = 4/36 = 1/9.
Why not the others: A (4/21) - used unordered outcomes; C (5/36) - miscounted by one; D (1/11) - assumed all sums equally likely.
Answer: 1/9 (option B)
```

*Generator:* `template:quant` · *Concepts:* QA-PROB-01
*Validator verdict:* **accept** · predicted difficulty: easy

---

### QA-17 - QA / Progressions (number of terms) - medium

**Q.** How many terms of the arithmetic progression 4, 10, 16, ... must be added to get a sum of 602? (Type in your answer.)

**Answer:** 14

**Explanation:**

```
Step 1: S = n/2 (2 x 4 + (n-1) 6) = 602.
Step 2: This gives 6n^2 + 2n - 1204 = 0.
Step 3: The positive integer root is n = 14 (the other root is negative).
Answer: 14
```

*Generator:* `template:quant` · *Concepts:* QA-PROG-01
*Validator verdict:* **accept** · predicted difficulty: medium

---

### QA-18 - QA / Averages (replacement) - easy

**Q.** The average of 8 numbers is 40. When one of the numbers, 35, is replaced by a new number, the average rises to 42. What is the new number? (Type in your answer.)

**Answer:** 51

**Explanation:**

```
Step 1: The total rises by 8 x 2 = 16.
Step 2: New number = 35 + 16 = 51.
Answer: 51
```

*Generator:* `template:quant` · *Concepts:* QA-AVG-01
*Validator verdict:* **accept** · predicted difficulty: easy

---

### QA-LLM-01 - QA / Time, Speed & Distance (relative speed) - medium

**Q.** Two cyclists start at the same time from towns P and Q, 90 km apart, and ride towards each other at 12 km/h and 18 km/h. A dog starts with the first cyclist and runs back and forth between the two cyclists at 25 km/h until they meet. What total distance does the dog run?

- **A.** 90 km
- **B.** 75 km
- **C.** 45 km
- **D.** 60 km

**Answer:** B (75 km)

**Explanation:**

```
Step 1: The cyclists close the gap at 12 + 18 = 30 km/h.
Step 2: They meet after 90 / 30 = 3 hours.
Step 3: The dog runs for the same 3 hours at 25 km/h, covering 25 x 3 = 75 km.
Answer: 75 km (option B)
```

*Generator:* `llm:claude-opus-5-5 (interactive session)` · *Concepts:* QA-TSD-01
*Validator verdict:* **accept** · predicted difficulty: hard

---

### QA-LLM-02 - QA / Percentages (ratio and percentage) - hard

**Q.** In a class the ratio of boys to girls is 3 : 2. Exactly 20% of the boys and 30% of the girls wear glasses. When 10 new girls, none of whom wear glasses, join the class, the share of students wearing glasses falls to 20%. How many students were in the class originally?

- **A.** 40
- **B.** 60
- **C.** 50
- **D.** 45

**Answer:** C (50)

**Explanation:**

```
Step 1: Let the class have 3k boys and 2k girls, i.e. 5k students.
Step 2: Students with glasses = 0.2 x 3k + 0.3 x 2k = 1.2k.
Step 3: After 10 girls join: 1.2k / (5k + 10) = 0.2, so 1.2k = k + 2 and k = 10.
Step 4: Original strength = 5 x 10 = 50.
Answer: 50 (option C)
```

*Generator:* `llm:claude-opus-5-5 (interactive session)` · *Concepts:* QA-RAT-01, QA-PL-02
*Validator verdict:* **accept** · predicted difficulty: hard

---

## DILR

### DILR-01a - DILR / Linear Arrangement (linear seating) - easy

```
5 friends - Aman, Bela, Chirag, Divya and Esha - sit in a row of 5 seats numbered 1 to 5 from left to right, all facing north. The following is known:
1. Chirag sits immediately to the left of Divya.
2. Bela and Esha sit next to each other.
3. Esha sits in seat 1.
4. Exactly 1 person sits between Aman and Chirag.
```

**Q.** Who sits immediately to the right of Chirag?

- **A.** Aman
- **B.** Esha
- **C.** Divya
- **D.** Bela

**Answer:** C (Divya)

**Explanation:**

```
Step 1: Without any clue there are 120 possible arrangements.
Step 2: Apply "Chirag sits immediately to the left of Divya." -> 24 arrangements remain.
Step 3: Apply "Esha sits in seat 1." -> 6 arrangements remain.
Step 4: Apply "Bela and Esha sit next to each other." -> 2 arrangements remain.
Step 5: Apply "Exactly 1 person sits between Aman and Chirag." -> 1 arrangement remains.
Step 6: The unique arrangement is 1: Esha, 2: Bela, 3: Chirag, 4: Divya, 5: Aman.
Step 7: Therefore the answer to 'Who sits immediately to the right of Chirag?' is Divya.
Answer: Divya (option C)
```

*Generator:* `template:dilr` · *Concepts:* DILR-ARR-01
*Validator verdict:* **accept** · predicted difficulty: easy

---

### DILR-01b - DILR / Linear Arrangement (linear seating) - easy

```
5 friends - Aman, Bela, Chirag, Divya and Esha - sit in a row of 5 seats numbered 1 to 5 from left to right, all facing north. The following is known:
1. Chirag sits immediately to the left of Divya.
2. Bela and Esha sit next to each other.
3. Esha sits in seat 1.
4. Exactly 1 person sits between Aman and Chirag.
```

**Q.** How many people sit between Bela and Chirag?

- **A.** 3
- **B.** 2
- **C.** 1
- **D.** 0

**Answer:** D (0)

**Explanation:**

```
Step 1: Without any clue there are 120 possible arrangements.
Step 2: Apply "Chirag sits immediately to the left of Divya." -> 24 arrangements remain.
Step 3: Apply "Esha sits in seat 1." -> 6 arrangements remain.
Step 4: Apply "Bela and Esha sit next to each other." -> 2 arrangements remain.
Step 5: Apply "Exactly 1 person sits between Aman and Chirag." -> 1 arrangement remains.
Step 6: The unique arrangement is 1: Esha, 2: Bela, 3: Chirag, 4: Divya, 5: Aman.
Step 7: Therefore the answer to 'How many people sit between Bela and Chirag?' is 0.
Answer: 0 (option D)
```

*Generator:* `template:dilr` · *Concepts:* DILR-ARR-01
*Validator verdict:* **accept** · predicted difficulty: easy

---

### DILR-02a - DILR / Linear Arrangement (linear seating) - medium

```
6 friends - Aman, Bela, Chirag, Divya, Esha and Farhan - sit in a row of 6 seats numbered 1 to 6 from left to right, all facing north. The following is known:
1. Exactly 2 people sit between Aman and Farhan.
2. Chirag and Farhan do not sit next to each other.
3. Divya sits somewhere to the left of Esha.
4. Farhan sits somewhere to the left of Divya.
5. Exactly 1 person sits between Divya and Esha.
```

**Q.** How many people sit between Divya and Farhan?

- **A.** 2
- **B.** 4
- **C.** 3
- **D.** 1

**Answer:** D (1)

**Explanation:**

```
Step 1: Without any clue there are 720 possible arrangements.
Step 2: Apply "Exactly 2 people sit between Aman and Farhan." -> 144 arrangements remain.
Step 3: Apply "Exactly 1 person sits between Divya and Esha." -> 32 arrangements remain.
Step 4: Apply "Divya sits somewhere to the left of Esha." -> 16 arrangements remain.
Step 5: Apply "Farhan sits somewhere to the left of Divya." -> 4 arrangements remain.
Step 6: Apply "Chirag and Farhan do not sit next to each other." -> 1 arrangement remains.
Step 7: The unique arrangement is 1: Farhan, 2: Bela, 3: Divya, 4: Aman, 5: Esha, 6: Chirag.
Step 8: Therefore the answer to 'How many people sit between Divya and Farhan?' is 1.
Answer: 1 (option D)
```

*Generator:* `template:dilr` · *Concepts:* DILR-ARR-01
*Validator verdict:* **accept** · predicted difficulty: medium

---

### DILR-02b - DILR / Linear Arrangement (linear seating) - medium

```
6 friends - Aman, Bela, Chirag, Divya, Esha and Farhan - sit in a row of 6 seats numbered 1 to 6 from left to right, all facing north. The following is known:
1. Exactly 2 people sit between Aman and Farhan.
2. Chirag and Farhan do not sit next to each other.
3. Divya sits somewhere to the left of Esha.
4. Farhan sits somewhere to the left of Divya.
5. Exactly 1 person sits between Divya and Esha.
```

**Q.** Who sits immediately to the right of Aman?

- **A.** Esha
- **B.** Chirag
- **C.** Divya
- **D.** Bela

**Answer:** A (Esha)

**Explanation:**

```
Step 1: Without any clue there are 720 possible arrangements.
Step 2: Apply "Exactly 2 people sit between Aman and Farhan." -> 144 arrangements remain.
Step 3: Apply "Exactly 1 person sits between Divya and Esha." -> 32 arrangements remain.
Step 4: Apply "Divya sits somewhere to the left of Esha." -> 16 arrangements remain.
Step 5: Apply "Farhan sits somewhere to the left of Divya." -> 4 arrangements remain.
Step 6: Apply "Chirag and Farhan do not sit next to each other." -> 1 arrangement remains.
Step 7: The unique arrangement is 1: Farhan, 2: Bela, 3: Divya, 4: Aman, 5: Esha, 6: Chirag.
Step 8: Therefore the answer to 'Who sits immediately to the right of Aman?' is Esha.
Answer: Esha (option A)
```

*Generator:* `template:dilr` · *Concepts:* DILR-ARR-01
*Validator verdict:* **accept** · predicted difficulty: medium

---

### DILR-03a - DILR / Scheduling & Matching (arrangement with attributes) - hard

```
5 friends - Aman, Bela, Chirag, Divya and Esha - sit in a row of 5 seats numbered 1 to 5 from left to right, all facing north. Each of them likes a different colour among Red, Blue, Green, Yellow and White. The following is known:
1. The person who likes Blue sits at one of the ends.
2. The person who likes Yellow sits immediately to the right of Bela.
3. Bela does not like Green.
4. Divya sits somewhere to the left of Bela.
5. Divya does not like White.
6. The person who likes White sits immediately to the right of Esha.
7. Exactly 1 person sits between Aman and Bela.
8. The persons who like Green and Yellow sit next to each other.
```

**Q.** Which colour does Chirag like?

- **A.** Yellow
- **B.** White
- **C.** Red
- **D.** Blue

**Answer:** A (Yellow)

**Explanation:**

```
Step 1: Without any clue there are 14400 possible arrangements.
Step 2: Apply "The person who likes Yellow sits immediately to the right of Bela." -> 2304 arrangements remain.
Step 3: Apply "The person who likes White sits immediately to the right of Esha." -> 432 arrangements remain.
Step 4: Apply "Exactly 1 person sits between Aman and Bela." -> 132 arrangements remain.
Step 5: Apply "Divya sits somewhere to the left of Bela." -> 48 arrangements remain.
Step 6: Apply "The persons who like Green and Yellow sit next to each other." -> 16 arrangements remain.
Step 7: Apply "Bela does not like Green." -> 4 arrangements remain.
Step 8: Apply "The person who likes Blue sits at one of the ends." -> 2 arrangements remain.
Step 9: Apply "Divya does not like White." -> 1 arrangement remains.
Step 10: The unique arrangement is 1: Divya (Blue), 2: Esha (Red), 3: Bela (White), 4: Chirag (Yellow), 5: Aman (Green).
Step 11: Therefore the answer to 'Which colour does Chirag like?' is Yellow.
Answer: Yellow (option A)
```

*Generator:* `template:dilr` · *Concepts:* DILR-ARR-01, DILR-SCH-01
*Validator verdict:* **accept** · predicted difficulty: hard

---

### DILR-03b - DILR / Scheduling & Matching (arrangement with attributes) - hard

```
5 friends - Aman, Bela, Chirag, Divya and Esha - sit in a row of 5 seats numbered 1 to 5 from left to right, all facing north. Each of them likes a different colour among Red, Blue, Green, Yellow and White. The following is known:
1. The person who likes Blue sits at one of the ends.
2. The person who likes Yellow sits immediately to the right of Bela.
3. Bela does not like Green.
4. Divya sits somewhere to the left of Bela.
5. Divya does not like White.
6. The person who likes White sits immediately to the right of Esha.
7. Exactly 1 person sits between Aman and Bela.
8. The persons who like Green and Yellow sit next to each other.
```

**Q.** Who sits immediately to the right of Esha?

- **A.** Divya
- **B.** Chirag
- **C.** Aman
- **D.** Bela

**Answer:** D (Bela)

**Explanation:**

```
Step 1: Without any clue there are 14400 possible arrangements.
Step 2: Apply "The person who likes Yellow sits immediately to the right of Bela." -> 2304 arrangements remain.
Step 3: Apply "The person who likes White sits immediately to the right of Esha." -> 432 arrangements remain.
Step 4: Apply "Exactly 1 person sits between Aman and Bela." -> 132 arrangements remain.
Step 5: Apply "Divya sits somewhere to the left of Bela." -> 48 arrangements remain.
Step 6: Apply "The persons who like Green and Yellow sit next to each other." -> 16 arrangements remain.
Step 7: Apply "Bela does not like Green." -> 4 arrangements remain.
Step 8: Apply "The person who likes Blue sits at one of the ends." -> 2 arrangements remain.
Step 9: Apply "Divya does not like White." -> 1 arrangement remains.
Step 10: The unique arrangement is 1: Divya (Blue), 2: Esha (Red), 3: Bela (White), 4: Chirag (Yellow), 5: Aman (Green).
Step 11: Therefore the answer to 'Who sits immediately to the right of Esha?' is Bela.
Answer: Bela (option D)
```

*Generator:* `template:dilr` · *Concepts:* DILR-ARR-01, DILR-SCH-01
*Validator verdict:* **accept** · predicted difficulty: hard

---

### DILR-04a - DILR / Data Interpretation (share) - easy

```
The table below gives the annual revenue (in Rs. crore) of four products of a company.
Product | 2022 | 2023 | 2024
Alpha | 120 | 150 | 210
Beta | 110 | 99 | 118
Gamma | 120 | 144 | 201
Delta | 190 | 266 | 372
```

**Q.** What percentage of the company's total revenue in 2024 came from Gamma? (Choose the nearest value.)

- **A.** 28.7%
- **B.** 43.2%
- **C.** 22.3%
- **D.** 13.1%

**Answer:** C (22.3%)

**Explanation:**

```
Step 1: Total revenue in 2024 = 210 + 118 + 201 + 372 = 901.
Step 2: Share of Gamma = 201 / 901 x 100 = 22.31%, i.e. about 22.3%.
Answer: 22.3% (option C)
```

*Generator:* `template:dilr` · *Concepts:* DILR-DI-01
*Validator verdict:* **accept** · predicted difficulty: easy

---

### DILR-05a - DILR / Data Interpretation (max_growth) - medium

```
The table below gives the annual revenue (in Rs. crore) of four products of a company.
Product | 2022 | 2023 | 2024
Alpha | 240 | 312 | 405
Beta | 190 | 285 | 285
Gamma | 210 | 262 | 366
Delta | 110 | 165 | 198
```

**Q.** Which product recorded the highest percentage growth in revenue from 2022 to 2024?

- **A.** Alpha
- **B.** Beta
- **C.** Gamma
- **D.** Delta

**Answer:** D (Delta)

**Explanation:**

```
Step 1: Growth% = (2024 value - 2022 value) / 2022 value x 100.
Step 2: Alpha: (405 - 240) / 240 x 100 = 68.8%
Step 3: Beta: (285 - 190) / 190 x 100 = 50.0%
Step 4: Gamma: (366 - 210) / 210 x 100 = 74.3%
Step 5: Delta: (198 - 110) / 110 x 100 = 80.0%
Step 6: Highest: Delta. Trap: Alpha has the largest absolute increase, but not the largest percentage increase.
Answer: Delta (option D)
```

*Generator:* `template:dilr` · *Concepts:* DILR-DI-01
*Validator verdict:* **accept** · predicted difficulty: medium

---

### DILR-06a - DILR / Data Interpretation (count_growth) - hard

```
The table below gives the annual revenue (in Rs. crore) of four products of a company.
Product | 2022 | 2023 | 2024
Alpha | 180 | 162 | 145
Beta | 150 | 180 | 216
Gamma | 110 | 137 | 191
Delta | 130 | 169 | 169
```

**Q.** For how many products did revenue grow by more than 10% in each of the two years (2022 to 2023 and 2023 to 2024)?

- **A.** 0
- **B.** 1
- **C.** 2
- **D.** 3

**Answer:** C (2)

**Explanation:**

```
Step 1: Compute both year-on-year growth rates for every product:
Step 2: Alpha: -10.0% then -10.5%
Step 3: Beta: 20.0% then 20.0%
Step 4: Gamma: 24.5% then 39.4%
Step 5: Delta: 30.0% then 0.0%
Step 6: Products with both rates above 10%: 2.
Answer: 2 (option C)
```

*Generator:* `template:dilr` · *Concepts:* DILR-DI-01
*Validator verdict:* **accept** · predicted difficulty: hard

---

## VARC

### VARC-01 - VARC / Para-jumble (4-sentence jumble) - easy

```
1. Through it, researchers detected objects that emit little visible light, such as pulsars.
2. For centuries, astronomers could study the sky only in the narrow band of visible light.
3. Later, space-based observatories added X-ray and infrared views that the atmosphere blocks.
4. Radio telescopes, developed in the twentieth century, opened a second window onto the universe.
```

**Q.** The 4 sentences given below, labelled 1 to 4, when properly sequenced form a coherent paragraph. Decide on the proper order and key in the sequence of 4 numbers as your answer.

**Answer:** 2413

**Explanation:**

```
Step 1: Sentence 2 is the opener: it introduces the subject (astronomy) without referring to anything earlier.
Step 2: Sentence 4 follows 2 because it states the next step in the argument.
Step 3: Sentence 1 follows 4 because it opens with 'Through it', which refers back to the previous sentence.
Step 4: Sentence 3 follows 1 because it opens with 'Later', which refers back to the previous sentence.
Step 5: Sentence 3 closes the paragraph with its conclusion.
Answer: 2413
```

*Generator:* `template:varc` · *Concepts:* VARC-PJ-01
*Validator verdict:* **accept** · predicted difficulty: easy

---

### VARC-02 - VARC / Para-jumble (5-sentence jumble) - medium

```
1. Firms facing weaker demand then slow their hiring and delay new investment.
2. This cooling of spending eventually reduces the pressure on prices.
3. When a central bank raises interest rates, borrowing becomes more expensive for households and firms.
4. As a result, people postpone purchases of cars and homes that they would have financed with loans.
5. The lag between the rate decision and its effect on inflation, however, can stretch to well over a year.
```

**Q.** The 5 sentences given below, labelled 1 to 5, when properly sequenced form a coherent paragraph. Decide on the proper order and key in the sequence of 5 numbers as your answer.

**Answer:** 34125

**Explanation:**

```
Step 1: Sentence 3 is the opener: it introduces the subject (economics) without referring to anything earlier.
Step 2: Sentence 4 follows 3 because it opens with 'As a result', which refers back to the previous sentence.
Step 3: Sentence 1 follows 4 because the word 'then' points back to what was just said.
Step 4: Sentence 2 follows 1 because it opens with 'This', which refers back to the previous sentence.
Step 5: Sentence 5 follows 2 because the word 'its' points back to what was just said.
Step 6: Sentence 5 closes the paragraph with its conclusion.
Answer: 34125
```

*Generator:* `template:varc` · *Concepts:* VARC-PJ-01
*Validator verdict:* **accept** · predicted difficulty: medium

---

### VARC-03 - VARC / Para-jumble (5-sentence jumble) - hard

```
1. When the ice melts, it exposes darker ocean water that absorbs far more of that energy.
2. Scientists describe this self-reinforcing cycle as the ice-albedo feedback.
3. The extra heat warms the water and melts still more ice.
4. Arctic sea ice reflects most of the sunlight that falls on it back into space.
5. It helps explain why the Arctic is warming considerably faster than the global average.
```

**Q.** The 5 sentences given below, labelled 1 to 5, when properly sequenced form a coherent paragraph. Decide on the proper order and key in the sequence of 5 numbers as your answer.

**Answer:** 41325

**Explanation:**

```
Step 1: Sentence 4 is the opener: it introduces the subject (climate science) without referring to anything earlier.
Step 2: Sentence 1 follows 4 because the word 'it' points back to what was just said and it picks up 'ice' from it.
Step 3: Sentence 3 follows 1 because it opens with 'The extra', which refers back to the previous sentence.
Step 4: Sentence 2 follows 3 because the word 'this' points back to what was just said.
Step 5: Sentence 5 follows 2 because it opens with 'It', which refers back to the previous sentence.
Step 6: Sentence 5 closes the paragraph with its conclusion.
Answer: 41325
```

*Generator:* `template:varc` · *Concepts:* VARC-PJ-01
*Validator verdict:* **accept** · predicted difficulty: hard

---

### VARC-04 - VARC / Odd Sentence Out (odd one out) - easy

```
1. Children do not learn their first language by memorising lists of sentences.
2. Instead, they infer the underlying rules from the speech they hear around them.
3. The duration of each waggle run, in turn, tells the other bees how far away the flowers are.
4. Evidence for this comes from errors such as 'goed' and 'mouses', which no adult ever taught them.
5. These mistakes show that the child has extracted a general rule and is applying it too widely.
```

**Q.** Five sentences related to a topic are given below. Four of them can be put together to form a coherent paragraph. Identify the odd sentence and key in its number.

**Answer:** 3

**Explanation:**

```
Step 1: The common theme of sentences 1, 2, 4, 5 is linguistics: children do not learn their first language by memorising lists of sentences...
Step 2: Sentence 3 is about biology ('The duration of each waggle run, in turn, tells the other be...'), which none of the other sentences develops.
Step 3: Removing it leaves a paragraph whose sentences follow one another logically.
Answer: 3
```

*Generator:* `template:varc` · *Concepts:* VARC-OO-01
*Validator verdict:* **accept** · predicted difficulty: medium

---

### VARC-05 - VARC / Odd Sentence Out (odd one out) - medium

```
1. Before the printing press, every copy of a book had to be written out by hand.
2. Firms facing weaker demand then slow their hiring and delay new investment.
3. Copying was slow and costly, so books remained rare possessions of monasteries and the wealthy.
4. Movable type changed this by allowing hundreds of identical pages to be produced in a day.
5. Cheaper books, in turn, created a market for readers outside the elite.
```

**Q.** Five sentences related to a topic are given below. Four of them can be put together to form a coherent paragraph. Identify the odd sentence and key in its number.

**Answer:** 2

**Explanation:**

```
Step 1: The common theme of sentences 1, 3, 4, 5 is history of technology: before the printing press, every copy of a book had to be written out by hand...
Step 2: Sentence 2 is about economics ('Firms facing weaker demand then slow their hiring and delay ...'), which none of the other sentences develops.
Step 3: Removing it leaves a paragraph whose sentences follow one another logically.
Answer: 2
```

*Generator:* `template:varc` · *Concepts:* VARC-OO-01
*Validator verdict:* **accept** · predicted difficulty: hard

---

### VARC-06 - VARC / Odd Sentence Out (odd one out) - hard

```
1. People tend to judge how likely an event is by how easily examples of it come to mind.
2. Psychologists call this shortcut the availability heuristic.
3. Because dramatic events such as plane crashes are widely reported, they are recalled easily.
4. Consequently, many people overestimate the risk of flying while underestimating more common dangers.
5. Insurance companies employ actuaries to price risks as accurately as possible.
```

**Q.** Five sentences related to a topic are given below. Four of them can be put together to form a coherent paragraph. Identify the odd sentence and key in its number.

**Answer:** 5

**Explanation:**

```
Step 1: The common theme of sentences 1, 2, 3, 4 is psychology: people tend to judge how likely an event is by how easily examples of it come to mind...
Step 2: Sentence 5 ('Insurance companies employ actuaries to price risks as accur...') is on the same broad subject but does not continue the argument: no other sentence refers to it and it introduces an idea the paragraph never develops.
Step 3: Removing it leaves a paragraph whose sentences follow one another logically.
Answer: 5
```

*Generator:* `template:varc` · *Concepts:* VARC-OO-01
*Validator verdict:* **accept** · predicted difficulty: hard

---

### VARC-RC-01 - VARC / Reading Comprehension (main idea) - medium

```
Every flat map of the Earth is a compromise. A sphere cannot be unrolled onto a plane without stretching or tearing, so mapmakers must decide which property to sacrifice. The Mercator projection, designed in 1569 for navigation, preserves angles: a straight line drawn on it corresponds to a constant compass bearing, which made it invaluable to sailors. The price is size. Regions far from the equator are inflated, so Greenland appears roughly as large as Africa, although Africa is about fourteen times bigger. Equal-area projections correct this but distort shapes, making continents look stretched or squashed. Critics have argued that the Mercator map's long dominance in classrooms shaped how people perceive the relative importance of nations. Its defenders reply that the projection was never meant for wall charts of the world and that the fault lies with how it was used, not with how it was made. Both sides agree on one point: no projection is neutral, and choosing one is a decision about what to show accurately and what to misrepresent.
```

**Q.** Which of the following best captures the central idea of the passage?

- **A.** Every flat map involves trade-offs, so choosing a projection decides what is shown accurately.
- **B.** The Mercator projection is the most accurate world map and belongs in every classroom.
- **C.** Equal-area projections are superior to the Mercator projection for every purpose.
- **D.** Mapmakers deliberately enlarged northern countries to exaggerate their importance.

**Answer:** A (Every flat map involves trade-offs, so choosing a projection decides what is shown accurately.)

**Explanation:**

```
Step 1: The passage opens with the claim that every flat map is a compromise and closes by saying no projection is neutral.
Step 2: The Mercator and equal-area projections are examples of that trade-off (angles versus size versus shape).
Step 3: B and C are extreme and contradict the passage; D attributes intent that the passage never claims.
Answer: A
```

*Generator:* `llm:claude-opus-5-5 (interactive session)` · *Concepts:* VARC-RC-01
*Validator verdict:* **accept** · predicted difficulty: easy

---

### VARC-RC-02 - VARC / Reading Comprehension (inference) - hard

```
Every flat map of the Earth is a compromise. A sphere cannot be unrolled onto a plane without stretching or tearing, so mapmakers must decide which property to sacrifice. The Mercator projection, designed in 1569 for navigation, preserves angles: a straight line drawn on it corresponds to a constant compass bearing, which made it invaluable to sailors. The price is size. Regions far from the equator are inflated, so Greenland appears roughly as large as Africa, although Africa is about fourteen times bigger. Equal-area projections correct this but distort shapes, making continents look stretched or squashed. Critics have argued that the Mercator map's long dominance in classrooms shaped how people perceive the relative importance of nations. Its defenders reply that the projection was never meant for wall charts of the world and that the fault lies with how it was used, not with how it was made. Both sides agree on one point: no projection is neutral, and choosing one is a decision about what to show accurately and what to misrepresent.
```

**Q.** The defenders of the Mercator projection mentioned in the passage would most likely agree that:

- **A.** Greenland is in fact roughly comparable in size to Africa.
- **B.** a tool designed for one purpose can mislead when used for another.
- **C.** equal-area projections preserve both the shapes and the sizes of regions.
- **D.** modern sailors no longer need maps that preserve compass bearings.

**Answer:** B (a tool designed for one purpose can mislead when used for another.)

**Explanation:**

```
Step 1: The defenders say the projection was never meant for wall charts and that the fault lies with how it was used.
Step 2: That is a claim that a navigation tool misleads when it is repurposed, which is option B.
Step 3: A is factually contradicted (Africa is about fourteen times bigger); C contradicts the passage; D is never discussed.
Answer: B
```

*Generator:* `llm:claude-opus-5-5 (interactive session)` · *Concepts:* VARC-RC-01
*Validator verdict:* **review** · predicted difficulty: easy · flags: difficulty_label: labelled hard, classifier predicts easy

---

### VARC-RC-03 - VARC / Reading Comprehension (detail) - easy

```
In many countries, the share of citizens registered as organ donors differs enormously between neighbours with similar cultures. The difference is explained less by attitudes than by the form people fill in. Where citizens must tick a box to become donors, registration rates are typically low; where they are donors by default and must tick a box to opt out, rates are often above ninety per cent. Economists see this as evidence that defaults carry weight because choosing requires effort and because a default is read as an implicit recommendation. Yet a high registration rate does not automatically translate into more transplants. Families are usually consulted at the time of death, and in several opt-out countries doctors rarely proceed against a family's wishes. The design of the form, in other words, matters, but it works within a system of practices that a checkbox cannot change.
```

**Q.** According to the passage, why do default options influence people's choices?

- **A.** Because people are legally required to accept the default option.
- **B.** Because choosing takes effort and a default reads as a recommendation.
- **C.** Because families usually prefer whatever option is the default one.
- **D.** Because doctors actively recommend the default option to patients.

**Answer:** B (Because choosing takes effort and a default reads as a recommendation.)

**Explanation:**

```
Step 1: The passage states the economists' explanation directly: choosing requires effort, and a default is read as an implicit recommendation.
Step 2: Option B restates both reasons; the others introduce claims the passage does not make.
Answer: B
```

*Generator:* `llm:claude-opus-5-5 (interactive session)` · *Concepts:* VARC-RC-01
*Validator verdict:* **accept** · predicted difficulty: easy

---

### VARC-RC-04 - VARC / Reading Comprehension (tone) - medium

```
In many countries, the share of citizens registered as organ donors differs enormously between neighbours with similar cultures. The difference is explained less by attitudes than by the form people fill in. Where citizens must tick a box to become donors, registration rates are typically low; where they are donors by default and must tick a box to opt out, rates are often above ninety per cent. Economists see this as evidence that defaults carry weight because choosing requires effort and because a default is read as an implicit recommendation. Yet a high registration rate does not automatically translate into more transplants. Families are usually consulted at the time of death, and in several opt-out countries doctors rarely proceed against a family's wishes. The design of the form, in other words, matters, but it works within a system of practices that a checkbox cannot change.
```

**Q.** The author's attitude towards opt-out registration as a policy tool is best described as:

- **A.** unreserved enthusiasm for its power to raise donations.
- **B.** measured approval, noting limits set by other practices.
- **C.** firm rejection of it as both ineffective and coercive.
- **D.** neutral indifference to whatever outcomes it produces.

**Answer:** B (measured approval, noting limits set by other practices.)

**Explanation:**

```
Step 1: The author accepts that the form matters (registration above ninety per cent under opt-out).
Step 2: But the author adds that high registration does not automatically mean more transplants, because families and doctors' practices intervene.
Step 3: Approval with a qualification is option B; A ignores the caveat, C ignores the approval, D ignores that the author takes a position.
Answer: B
```

*Generator:* `llm:claude-opus-5-5 (interactive session)` · *Concepts:* VARC-RC-01
*Validator verdict:* **accept** · predicted difficulty: hard

---

