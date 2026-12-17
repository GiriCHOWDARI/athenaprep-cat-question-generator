"""Quantitative Aptitude generator: parametrised templates with independent verifiers.

Each template has two halves that never share code:

* `gen(rng, difficulty)` picks parameters, writes the stem, computes the answer
  with the *textbook shortcut* (the method a student is taught), builds
  distractors from explicit error models and writes a step-by-step explanation.
* `verify(params, difficulty)` recomputes the answer from the raw parameters
  by a *different* route (simulation, brute-force enumeration, or symbolic
  solving with sympy).

The validator calls `verify` and compares with the stored key, so a bug in a
shortcut formula, a typo in a parameter, or a swapped option label is caught.
Difficulty is controlled by the number of reasoning steps, the concepts that
must be combined, and how close the traps are to the answer.
"""
from __future__ import annotations

import itertools
import math
import random
from dataclasses import dataclass
from fractions import Fraction as F
from typing import Any, Callable

import sympy as sp

from ..schema import Question
from .common import build_options, fmt, steps


@dataclass
class Template:
    name: str
    topic: str
    gen: Callable[[random.Random, str], dict[str, Any]]
    verify: Callable[[dict[str, Any], str], F]


TEMPLATES: dict[str, Template] = {}


def template(name: str, topic: str):
    def deco(gen):
        TEMPLATES[name] = Template(name, topic, gen, None)  # type: ignore[arg-type]
        return gen
    return deco


def verifier(name: str):
    def deco(fn):
        TEMPLATES[name].verify = fn
        return fn
    return deco


# =========================================================== Time & Work
@template("time_work", "Time & Work")
def _gen_tw(rng: random.Random, d: str):
    if d == "easy":
        a, b = rng.choice([(10, 15), (12, 24), (20, 30), (6, 12), (15, 10), (18, 9)])
        ans = F(a * b, a + b)
        stem = (f"A can complete a task in {a} days and B can complete the same task in {b} days. "
                f"Working together, in how many days will they complete the task?")
        expl = steps(f"A's one-day work = 1/{a}; B's one-day work = 1/{b}.",
                     f"Together they do 1/{a} + 1/{b} = {fmt(F(1,a)+F(1,b))} of the task per day.",
                     f"Time = 1 / ({fmt(F(1,a)+F(1,b))}) = {fmt(ans)} days.")
        dis = [((a + b) / 2, "averaged the two times"), (a + b, "added the times"), (abs(a - b) or a / 2, "subtracted the times")]
        return dict(subtopic="combined work", stem=stem, answer=ans, unit="days", dis=dis, expl=expl,
                    concepts=["QA-TW-01"], params=dict(a=a, b=b))
    if d == "medium":
        a, b, k = rng.choice([(20, 30, 6), (12, 18, 3), (15, 20, 4), (24, 36, 6), (30, 45, 9), (16, 48, 6)])
        done = k * (F(1, a) + F(1, b))
        ans = (1 - done) * b
        stem = (f"A alone can finish a project in {a} days and B alone in {b} days. They start together, "
                f"but A leaves after {k} days. How many more days does B need to finish the remaining work?")
        expl = steps(f"Combined rate = 1/{a} + 1/{b} = {fmt(F(1,a)+F(1,b))} per day.",
                     f"Work done in {k} days = {k} x {fmt(F(1,a)+F(1,b))} = {fmt(done)}.",
                     f"Remaining work = 1 - {fmt(done)} = {fmt(1-done)}.",
                     f"B alone needs {fmt(1-done)} x {b} = {fmt(ans)} days.")
        dis = [(ans + k, "counted the total time instead of the extra time"),
               ((1 - k * F(1, b)) * b, "ignored A's contribution"),
               ((1 - done) * a, "let A finish the remainder")]
        return dict(subtopic="partial work", stem=stem, answer=ans, unit="days", dis=dis, expl=expl,
                    concepts=["QA-TW-02"], params=dict(a=a, b=b, k=k))
    # hard: two inlet pipes and a leak
    p, q, l = rng.choice([(10, 15, 20), (12, 20, 15), (6, 9, 12), (8, 12, 16), (9, 18, 12), (10, 12, 15)])
    net = F(1, p) + F(1, q) - F(1, l)
    ans = 1 / net
    stem = (f"Pipe P can fill an empty tank in {p} hours and pipe Q in {q} hours. A leak at the bottom can "
            f"empty the full tank in {l} hours. If P and Q are opened together while the leak is active, "
            f"how many hours will it take to fill the empty tank?")
    expl = steps(f"Filling rates: P = 1/{p}, Q = 1/{q} per hour; leak = -1/{l} per hour.",
                 f"Net rate = 1/{p} + 1/{q} - 1/{l} = {fmt(net)} of the tank per hour.",
                 f"Time = 1 / ({fmt(net)}) = {fmt(ans)} hours.",
                 "Trap: adding the leak's rate instead of subtracting it.")
    dis = [(1 / (F(1, p) + F(1, q) + F(1, l)), "added the leak's rate"),
           (1 / (F(1, p) + F(1, q)), "ignored the leak"),
           (F(p + q, 2), "averaged the pipe times")]
    return dict(subtopic="pipes with leak", stem=stem, answer=ans, unit="hours", dis=dis, expl=expl,
                concepts=["QA-TW-03"], params=dict(p=p, q=q, l=l))


@verifier("time_work")
def _ver_tw(pr, d):
    # Independent route: simulate the tank/job in small exact time slices.
    if d == "easy":
        rates = [F(1, pr["a"]), F(1, pr["b"])]
        return _simulate([(None, sum(rates))])
    if d == "medium":
        both = F(1, pr["a"]) + F(1, pr["b"])
        work = F(0)
        for _ in range(pr["k"]):
            work += both
        days = F(0)
        while work + F(1, pr["b"]) <= 1:
            work += F(1, pr["b"])
            days += 1
        return days + (1 - work) / F(1, pr["b"])
    return _simulate([(None, F(1, pr["p"]) + F(1, pr["q"]) - F(1, pr["l"]))])


def _simulate(phases):
    rate = phases[0][1]
    t, w = F(0), F(0)
    while w + rate <= 1:
        w += rate
        t += 1
    return t + (1 - w) / rate


# ====================================================== Profit, Loss, Discount
@template("profit_discount", "Profit & Loss")
def _gen_pl(rng, d):
    if d == "easy":
        cp, m, disc = rng.choice([(400, 25, 10), (800, 50, 20), (500, 40, 10), (1200, 40, 20), (600, 30, 10)])
        mp = F(cp) * (100 + m) / 100
        sp_ = mp * (100 - disc) / 100
        ans = (sp_ - cp) / cp * 100
        stem = (f"A shopkeeper marks an article costing Rs. {cp} at {m}% above its cost price and then allows a "
                f"discount of {disc}% on the marked price. What is his profit percentage?")
        expl = steps(f"Marked price = {cp} x {fmt(F(100+m,100))} = {fmt(mp)}.",
                     f"Selling price = {fmt(mp)} x {fmt(F(100-disc,100))} = {fmt(sp_)}.",
                     f"Profit% = ({fmt(sp_)} - {cp}) / {cp} x 100 = {fmt(ans)}%.")
        dis = [(m - disc, "subtracted the percentages"), (m - disc + F(m * disc, 100), "wrong sign in successive change"),
               ((sp_ - cp) / mp * 100, "took profit on marked price")]
        return dict(subtopic="markup and discount", stem=stem, answer=ans, unit="%", dis=dis, expl=expl,
                    concepts=["QA-PL-01"], params=dict(cp=cp, m=m, disc=disc))
    if d == "medium":
        d1, d2, prof, sp_ = rng.choice([(20, 10, 20, 864), (25, 20, 50, 1350), (10, 10, 8, 729), (20, 25, 20, 720)])
        # SP is after two successive discounts on MP; profit% on CP is given; find MP.
        cp = F(sp_) * 100 / (100 + prof)
        mp = F(sp_) / (F(100 - d1, 100) * F(100 - d2, 100))
        ans = mp
        stem = (f"After two successive discounts of {d1}% and {d2}% on the marked price, an article is sold for "
                f"Rs. {sp_}, which gives the seller a profit of {prof}%. What is the marked price of the article?")
        expl = steps(f"Successive discounts multiply: SP = MP x {fmt(F(100-d1,100))} x {fmt(F(100-d2,100))}.",
                     f"MP = {sp_} / ({fmt(F(100-d1,100) * F(100-d2,100))}) = {fmt(mp)}.",
                     f"(The cost price, {sp_} / {fmt(F(100+prof,100))} = {fmt(cp)}, is not needed: the profit figure is a distractor.)")
        dis = [(F(sp_) / F(100 - d1 - d2, 100), "added the discounts"), (cp, "returned the cost price"),
               (cp * F(100 + d1 + d2, 100), "applied discounts to cost")]
        return dict(subtopic="successive discounts", stem=stem, answer=ans, unit="", prefix="Rs. ", dis=dis, expl=expl,
                    concepts=["QA-PL-01", "QA-PL-02"], params=dict(d1=d1, d2=d2, prof=prof, sp=sp_))
    # hard: dishonest dealer
    loss, w = rng.choice([(4, 800), (10, 800), (5, 900), (20, 750), (15, 800)])
    ans = (F(100 - loss, 100) * 1000 / w - 1) * 100
    stem = (f"A dishonest dealer claims to sell his goods at a {loss}% loss on cost price, but he uses a weight of "
            f"{w} g in place of 1 kg. What is his actual profit percentage?")
    expl = steps(f"For every 1000 g he charges for, he hands over only {w} g.",
                 f"Revenue for the {w} g he gives = {fmt(F(100-loss,100))} x cost of 1000 g.",
                 f"Profit% = ({fmt(F(100-loss,100))} x 1000/{w} - 1) x 100 = {fmt(ans)}%.",
                 "Trap: subtracting the loss from the weight gain directly.")
    dis = [(F(1000 - w, w) * 100 - loss, "subtracted the percentages"), (F(1000 - w, 10) - loss, "used grams as percentage of 1000 and subtracted"),
           (F(1000 - w, w) * 100, "ignored the declared loss")]
    return dict(subtopic="false weights", stem=stem, answer=ans, unit="%", dis=dis, expl=expl,
                concepts=["QA-PL-01", "QA-PL-02"], params=dict(loss=loss, w=w))


@verifier("profit_discount")
def _ver_pl(pr, d):
    x = sp.Symbol("x", positive=True)
    if d == "easy":
        cp = pr["cp"]
        sp_ = sp.Rational(cp) * sp.Rational(100 + pr["m"], 100) * sp.Rational(100 - pr["disc"], 100)
        return F(str((sp_ - cp) / cp * 100))
    if d == "medium":
        sol = sp.solve(sp.Eq(x * sp.Rational(100 - pr["d1"], 100) * sp.Rational(100 - pr["d2"], 100), pr["sp"]), x)
        return F(str(sol[0]))
    # simulate one transaction: cost per gram = 1
    cost_given = pr["w"] * 1
    revenue = sp.Rational(1000) * sp.Rational(100 - pr["loss"], 100)
    return F(str((revenue - cost_given) / cost_given * 100))


# ======================================================= Interest
@template("interest", "Simple & Compound Interest")
def _gen_ci(rng, d):
    P, r = rng.choice([(5000, 10), (8000, 5), (10000, 20), (12500, 8), (6250, 4), (20000, 15), (4000, 10)])
    if d == "easy":
        A = F(P) * F(100 + r, 100) ** 2
        ans = A - P
        stem = f"What is the compound interest on Rs. {P} for 2 years at {r}% per annum, compounded annually?"
        expl = steps(f"Amount = {P} x (1 + {r}/100)^2 = {P} x {fmt(F(100+r,100)**2)} = {fmt(A)}.",
                     f"CI = {fmt(A)} - {P} = {fmt(ans)}.")
        dis = [(F(P * r * 2, 100), "computed simple interest"), (A, "returned the amount"), (F(P * r * 2, 100) + F(P * r * r, 100 * 100) * 2, "double counted interest on interest")]
        return dict(subtopic="compound interest", stem=stem, answer=ans, prefix="Rs. ", unit="", dis=dis, expl=expl,
                    concepts=["QA-SI-01"], params=dict(P=P, r=r, n=2))
    n = 2 if d == "medium" else 3
    if n == 2:
        ans = F(P) * F(r, 100) ** 2
        expl = steps(f"For 2 years, CI - SI = P (r/100)^2.",
                     f"= {P} x ({fmt(F(r,100))})^2 = {fmt(ans)}.")
        dis = [(F(P * r, 100), "one year's simple interest"), (ans * 2, "doubled the second-year term"), (ans * 3, "used the 3-year multiplier")]
    else:
        ans = F(P) * F(r, 100) ** 2 * (3 + F(r, 100))
        expl = steps("For 3 years, CI - SI = P (r/100)^2 (3 + r/100).",
                     f"= {P} x ({fmt(F(r,100))})^2 x {fmt(3 + F(r,100))} = {fmt(ans)}.",
                     "Trap: using the 2-year shortcut P (r/100)^2, or multiplying it by 3 without the cube term.")
        dis = [(F(P) * F(r, 100) ** 2, "used the 2-year formula"), (F(P) * F(r, 100) ** 2 * 3, "dropped the cube term"),
               (F(P) * F(r, 100) ** 3, "used only the cube term")]
    stem = (f"Find the difference between the compound interest (compounded annually) and the simple interest "
            f"on Rs. {P} for {n} years at {r}% per annum.")
    return dict(subtopic=f"CI - SI over {n} years", stem=stem, answer=ans, prefix="Rs. ", unit="", dis=dis, expl=expl,
                concepts=["QA-SI-02", "QA-SI-01"], params=dict(P=P, r=r, n=n))


@verifier("interest")
def _ver_ci(pr, d):
    bal, si = F(pr["P"]), F(0)
    for _ in range(pr["n"]):
        bal += bal * F(pr["r"], 100)
        si += F(pr["P"]) * F(pr["r"], 100)
    ci = bal - pr["P"]
    return ci if d == "easy" else ci - si


# ======================================================= Trains
@template("trains", "Time, Speed & Distance")
def _gen_trains(rng, d):
    if d == "easy":
        l1, l2, u, v = rng.choice([(150, 100, 50, 40), (120, 180, 60, 48), (200, 160, 45, 63), (110, 90, 40, 32)])
        rel = F(u + v) * F(5, 18)
        ans = F(l1 + l2) / rel
        stem = (f"Two trains of lengths {l1} m and {l2} m are running on parallel tracks in opposite directions at "
                f"{u} km/h and {v} km/h. How many seconds will they take to cross each other completely?")
        expl = steps(f"Relative speed (opposite directions) = {u} + {v} = {u+v} km/h = {u+v} x 5/18 = {fmt(rel)} m/s.",
                     f"Distance to cover = {l1} + {l2} = {l1+l2} m.",
                     f"Time = {l1+l2} / {fmt(rel)} = {fmt(ans)} seconds.")
        dis = [(F(l1 + l2) / (abs(u - v) * F(5, 18)), "used the difference of speeds"), (F(l1 + l2) / (u + v), "forgot to convert km/h to m/s"),
               (F(max(l1, l2)) / rel, "used only one train's length")]
        return dict(subtopic="crossing, opposite directions", stem=stem, answer=ans, unit="seconds", dis=dis, expl=expl,
                    concepts=["QA-TSD-01"], params=dict(l1=l1, l2=l2, u=u, v=v, dir=-1))
    if d == "medium":
        l1, l2, u, v = rng.choice([(150, 100, 72, 54), (120, 130, 90, 72), (200, 250, 99, 45), (180, 120, 80, 62)])
        rel = F(u - v) * F(5, 18)
        ans = F(l1 + l2) / rel
        stem = (f"A train {l1} m long running at {u} km/h overtakes another train {l2} m long running at {v} km/h "
                f"in the same direction on a parallel track. How many seconds does the overtaking take?")
        expl = steps(f"Relative speed (same direction) = {u} - {v} = {u-v} km/h = {u-v} x 5/18 = {fmt(rel)} m/s.",
                     f"Distance = {l1} + {l2} = {l1+l2} m.",
                     f"Time = {l1+l2} / {fmt(rel)} = {fmt(ans)} seconds.")
        dis = [(F(l1 + l2) / ((u + v) * F(5, 18)), "added the speeds"), (F(l1) / rel, "used only the faster train's length"),
               (F(l1 + l2) / (u - v), "forgot to convert km/h to m/s")]
        return dict(subtopic="overtaking, same direction", stem=stem, answer=ans, unit="seconds", dis=dis, expl=expl,
                    concepts=["QA-TSD-01"], params=dict(l1=l1, l2=l2, u=u, v=v, dir=1))
    # hard: pole and platform -> train length
    t1, t2, P = rng.choice([(15, 25, 200), (12, 30, 270), (18, 27, 135), (20, 32, 240), (9, 24, 375)])
    speed = F(P, t2 - t1)
    ans = speed * t1
    stem = (f"A train crosses a signal pole in {t1} seconds and a platform {P} m long in {t2} seconds, running at "
            f"a constant speed. What is the length of the train?")
    expl = steps(f"Crossing the pole covers L metres in {t1} s; the platform covers L + {P} metres in {t2} s.",
                 f"The extra {P} m take {t2} - {t1} = {t2-t1} s, so speed = {P} / {t2-t1} = {fmt(speed)} m/s.",
                 f"Train length L = {fmt(speed)} x {t1} = {fmt(ans)} m.")
    dis = [(speed * t2, "multiplied by the platform time"), (F(P * t1, t2), "scaled the platform by the time ratio"),
           (speed * t2 - P + F(P, 2), "averaged lengths")]
    return dict(subtopic="pole and platform", stem=stem, answer=ans, unit="m", dis=dis, expl=expl,
                concepts=["QA-TSD-01"], params=dict(t1=t1, t2=t2, P=P))


@verifier("trains")
def _ver_trains(pr, d):
    if d in ("easy", "medium"):
        # positions: rear of the moving train vs front of the other; solve gap closure symbolically
        t = sp.Symbol("t", positive=True)
        u, v = sp.Rational(pr["u"]) * 1000 / 3600, sp.Rational(pr["v"]) * 1000 / 3600
        closing = u + v if pr["dir"] == -1 else u - v
        sol = sp.solve(sp.Eq(closing * t, pr["l1"] + pr["l2"]), t)
        return F(str(sol[0]))
    L, s = sp.symbols("L s", positive=True)
    sol = sp.solve([sp.Eq(L, s * pr["t1"]), sp.Eq(L + pr["P"], s * pr["t2"])], [L, s], dict=True)[0]
    return F(str(sol[L]))


# ======================================================= Average speed & boats
@template("speed_average", "Time, Speed & Distance")
def _gen_avg(rng, d):
    if d == "easy":
        x, y = rng.choice([(40, 60), (30, 60), (45, 90), (36, 54), (20, 30)])
        ans = F(2 * x * y, x + y)
        stem = f"A cyclist covers two equal halves of a journey at {x} km/h and {y} km/h respectively. What is the average speed for the whole journey?"
        expl = steps("For equal distances, average speed = 2xy / (x + y), the harmonic mean.",
                     f"= 2 x {x} x {y} / ({x} + {y}) = {fmt(ans)} km/h.",
                     "Trap: the arithmetic mean overstates the average because more time is spent at the lower speed.")
        dis = [(F(x + y, 2), "used the arithmetic mean"), (F(x * y, x + y), "forgot the factor 2"), (y - x, "took the difference")]
        return dict(subtopic="harmonic mean", stem=stem, answer=ans, unit="km/h", dis=dis, expl=expl,
                    concepts=["QA-TSD-03"], params=dict(speeds=[x, y]))
    if d == "medium":
        down, up = rng.choice([(18, 12), (20, 12), (15, 9), (24, 16), (21, 15)])
        dist = rng.choice([36, 48, 72, 60])
        ans = F(dist, down) + F(dist, up)
        b, s = F(down + up, 2), F(down - up, 2)
        stem = (f"A boat's speed in still water is {fmt(b)} km/h and the speed of the stream is {fmt(s)} km/h. "
                f"How many hours will the boat take to go {dist} km downstream and come back the same distance upstream?")
        expl = steps(f"Downstream speed = {fmt(b)} + {fmt(s)} = {down} km/h; upstream speed = {fmt(b)} - {fmt(s)} = {up} km/h.",
                     f"Time = {dist}/{down} + {dist}/{up} = {fmt(F(dist,down))} + {fmt(F(dist,up))} = {fmt(ans)} hours.")
        dis = [(F(2 * dist, b), "ignored the stream"), (F(dist, down) * 2, "used the downstream speed both ways"),
               (F(dist, up) * 2, "used the upstream speed both ways")]
        return dict(subtopic="boats round trip", stem=stem, answer=ans, unit="hours", dis=dis, expl=expl,
                    concepts=["QA-TSD-02"], params=dict(b=str(b), s=str(s), dist=dist))
    # hard: three equal distances
    x, y, z = rng.choice([(20, 30, 60), (30, 40, 60), (12, 15, 20), (40, 60, 120), (24, 36, 72)])
    ans = F(3, 1) / (F(1, x) + F(1, y) + F(1, z))
    stem = (f"A courier travels three equal stretches of a route at {x} km/h, {y} km/h and {z} km/h. "
            f"What is the average speed over the entire route?")
    expl = steps("Let each stretch be D km. Total time = D/x + D/y + D/z.",
                 f"Average speed = 3D / (D/{x} + D/{y} + D/{z}) = 3 / ({fmt(F(1,x)+F(1,y)+F(1,z))}) = {fmt(ans)} km/h.",
                 "This is the harmonic mean of the three speeds, not their arithmetic mean.")
    dis = [(F(x + y + z, 3), "used the arithmetic mean"), (F(2 * x * z, x + z), "harmonic mean of only the extremes"),
           (F(1) / (F(1, x) + F(1, y) + F(1, z)), "forgot the factor 3")]
    return dict(subtopic="harmonic mean of three", stem=stem, answer=ans, unit="km/h", dis=dis, expl=expl,
                concepts=["QA-TSD-03"], params=dict(speeds=[x, y, z]))


@verifier("speed_average")
def _ver_avg(pr, d):
    if d == "medium":
        b, s = F(pr["b"]), F(pr["s"])
        return pr["dist"] / (b + s) + pr["dist"] / (b - s)
    sp_ = pr["speeds"]
    D = math.lcm(*sp_)  # concrete distance per stretch
    total_time = sum(F(D, v) for v in sp_)
    return F(D * len(sp_)) / total_time


# ======================================================= Mixtures
@template("replacement", "Mixtures & Alligation")
def _gen_mix(rng, d):
    V, x = rng.choice([(40, 4), (50, 5), (80, 8), (60, 6), (100, 20), (40, 8), (64, 16)])
    n = {"easy": 1, "medium": 2, "hard": 3}[d]
    left = F(V) * (1 - F(x, V)) ** n
    if d == "hard":
        ans = (V - left) / left
        stem = (f"A container holds {V} litres of pure milk. {x} litres are drawn off and replaced with water. "
                f"The process is repeated two more times. What is the ratio of water to milk in the container now? "
                f"(Enter the value of water/milk as a fraction.)")
        expl = steps(f"Milk left after n operations = V (1 - x/V)^n = {V} x ({fmt(1-F(x,V))})^3 = {fmt(left)} litres.",
                     f"Water = {V} - {fmt(left)} = {fmt(V-left)} litres.",
                     f"Water : milk = {fmt(V-left)} / {fmt(left)} = {fmt(ans)}.")
        dis = [(F(n * x, V - n * x), "assumed the same amount of milk is removed each time"), (left / (V - left), "inverted the ratio"),
               ((V - F(V) * (1 - F(x, V)) ** 2) / (F(V) * (1 - F(x, V)) ** 2), "counted only two replacements")]
        return dict(subtopic="repeated replacement ratio", stem=stem, answer=ans, unit="", dis=dis, expl=expl,
                    concepts=["QA-MIX-01"], params=dict(V=V, x=x, n=n, ask="ratio"))
    times = "once" if n == 1 else "and the process is repeated once more"
    stem = (f"A vessel contains {V} litres of pure milk. {x} litres of milk are taken out and replaced with water, {times}. "
            f"How many litres of milk are now in the vessel?").replace("water, once.", "water.")
    expl = steps(f"Milk left = V (1 - x/V)^n with V = {V}, x = {x}, n = {n}.",
                 f"= {V} x ({fmt(1-F(x,V))})^{n} = {fmt(left)} litres.")
    dis = [(V - n * x, "subtracted the drawn quantity each time"), (F(V) * (1 - F(x, V)) ** (n + 1), "applied one extra replacement"),
           (V - x, "applied only one replacement")]
    return dict(subtopic="replacement", stem=stem, answer=left, unit="litres", dis=dis, expl=expl,
                concepts=["QA-MIX-01"], params=dict(V=V, x=x, n=n, ask="milk"))


@verifier("replacement")
def _ver_mix(pr, d):
    milk, water = F(pr["V"]), F(0)
    for _ in range(pr["n"]):
        frac = milk / (milk + water)
        milk -= pr["x"] * frac
        water -= pr["x"] * (1 - frac)
        water += pr["x"]
    return water / milk if pr["ask"] == "ratio" else milk


# ======================================================= Number system
def _factorize(n: int) -> dict[int, int]:
    f, p = {}, 2
    while p * p <= n:
        while n % p == 0:
            f[p] = f.get(p, 0) + 1
            n //= p
        p += 1
    if n > 1:
        f[n] = f.get(n, 0) + 1
    return f


def _pf(f):
    return " x ".join(f"{p}^{e}" if e > 1 else str(p) for p, e in sorted(f.items()))


@template("divisors", "Number System")
def _gen_div(rng, d):
    N = rng.choice({"easy": [360, 180, 504, 720, 840], "medium": [720, 1080, 1800, 2520, 1440],
                    "hard": [3600, 7200, 10800, 14400, 5400]}[d])
    f = _factorize(N)
    if d == "easy":
        ans = math.prod(e + 1 for e in f.values())
        stem = f"How many positive divisors does {N} have?"
        expl = steps(f"{N} = {_pf(f)}.", f"Number of divisors = " + " x ".join(f"({e}+1)" for e in f.values()) + f" = {ans}.")
        dis = [(math.prod(f.values()), "multiplied exponents without adding 1"), (ans - 2, "excluded 1 and the number itself"), (sum(e + 1 for e in f.values()), "added instead of multiplying")]
        sub = "count of divisors"
    elif d == "medium":
        e2 = f.get(2, 0)
        rest = math.prod(e + 1 for p, e in f.items() if p != 2)
        ans = e2 * rest
        stem = f"How many even positive divisors does {N} have?"
        expl = steps(f"{N} = {_pf(f)}.", f"An even divisor must use 2 at least once: the power of 2 has {e2} choices (1 to {e2}).",
                     f"Other primes contribute {rest} choices, so even divisors = {e2} x {rest} = {ans}.")
        dis = [(math.prod(e + 1 for e in f.values()), "counted all divisors"), (rest, "counted odd divisors"), ((e2 + 1) * rest // 2, "assumed half the divisors are even")]
        sub = "even divisors"
    else:
        ans = math.prod(e // 2 + 1 for e in f.values())
        stem = f"How many divisors of {N} are perfect squares?"
        expl = steps(f"{N} = {_pf(f)}.", "A square divisor uses each prime with an even exponent: floor(e/2) + 1 choices per prime.",
                     "Choices: " + " x ".join(f"({e // 2}+1)" for e in f.values()) + f" = {ans}.")
        dis = [(math.prod(e + 1 for e in f.values()), "counted all divisors"), (ans * 2, "allowed odd exponents too"), (max(ans - 1, 2), "excluded 1")]
        sub = "square divisors"
    return dict(subtopic=sub, stem=stem, answer=F(ans), unit="", dis=dis, expl=expl, concepts=["QA-NS-01"],
                params=dict(N=N), qtype="TITA" if d != "easy" else "MCQ")


@verifier("divisors")
def _ver_div(pr, d):
    N = pr["N"]
    divs = [k for k in range(1, N + 1) if N % k == 0]
    if d == "easy":
        return F(len(divs))
    if d == "medium":
        return F(sum(1 for k in divs if k % 2 == 0))
    return F(sum(1 for k in divs if math.isqrt(k) ** 2 == k))


@template("remainder", "Number System")
def _gen_rem(rng, d):
    a, m = rng.choice({"easy": [(2, 7), (3, 7), (2, 5), (3, 5), (4, 9)], "medium": [(7, 13), (5, 11), (3, 17), (6, 11)],
                       "hard": [(17, 23), (13, 19), (19, 29), (23, 31)]}[d])
    n = rng.choice({"easy": [20, 25, 31, 42], "medium": [100, 85, 123], "hard": [1000, 2023, 999, 1234]}[d])
    phi = m - 1  # m prime
    r = n % phi
    ans = pow(a, r if r else phi, m) % m
    stem = f"What is the remainder when {a}^{n} is divided by {m}?"
    expl = steps(f"{m} is prime and gcd({a}, {m}) = 1, so by Fermat/Euler {a}^{phi} leaves remainder 1 modulo {m}.",
                 f"{n} = {phi} x {n // phi} + {r}, so {a}^{n} leaves the same remainder as {a}^{r if r else phi}.",
                 f"{a}^{r if r else phi} = {a ** (r if r else phi)} and {a ** (r if r else phi)} mod {m} = {ans}.")
    wrong_r = pow(a, n % m, m)
    dis = [(wrong_r if wrong_r != ans else (ans + 1) % m or m - 1, "reduced the exponent modulo m instead of phi(m)"),
           (1 if ans != 1 else m - 1, "assumed the cycle ends at this exponent"), (m - ans if m - ans != ans else 2, "took the negative remainder")]
    dis = [(v if v != 0 else m - 1, w) for v, w in dis]
    # every option must be a possible remainder (0..m-1); otherwise it gives itself away
    extra = [(r_, "plausible remainder") for r_ in rng.sample(range(1, m), min(6, m - 1)) if r_ != ans]
    dis = [(v, w) for v, w in dis if 0 < v < m] + extra
    return dict(subtopic="power remainders", stem=stem, answer=F(ans), unit="", dis=dis, expl=expl,
                concepts=["QA-NS-02"], params=dict(a=a, n=n, m=m), max_value=m - 1)


@verifier("remainder")
def _ver_rem(pr, d):
    # brute-force repeated multiplication (no Euler shortcut)
    r = 1
    for _ in range(pr["n"]):
        r = (r * pr["a"]) % pr["m"]
    return F(r)


# ======================================================= Algebra
@template("quadratic", "Algebra")
def _gen_quad(rng, d):
    r1, r2 = rng.choice([(2, 5), (3, 4), (1, 6), (2, 7), (3, 5), (1, 8), (4, 5)])
    p, q = r1 + r2, r1 * r2
    if d == "hard":
        # irrational roots to block root-guessing
        p, q = rng.choice([(5, 3), (7, 2), (6, 4), (4, 1), (8, 5)])
    if d == "easy":
        ans = F(p * p - 2 * q)
        stem = f"If alpha and beta are the roots of x^2 - {p}x + {q} = 0, find the value of alpha^2 + beta^2."
        expl = steps(f"alpha + beta = {p} and alpha beta = {q}.", f"alpha^2 + beta^2 = (alpha + beta)^2 - 2 alpha beta = {p}^2 - 2 x {q} = {ans}.")
        dis = [(p * p, "forgot the -2q term"), (p * p + 2 * q, "added 2q"), (p * p - q, "subtracted q only once")]
        sub = "sum of squares of roots"
    elif d == "medium":
        ans = F(p * p - 2 * q, q * q)
        stem = f"If alpha and beta are the roots of x^2 - {p}x + {q} = 0, find 1/alpha^2 + 1/beta^2."
        expl = steps(f"alpha + beta = {p}, alpha beta = {q}.",
                     "1/alpha^2 + 1/beta^2 = (alpha^2 + beta^2) / (alpha beta)^2.",
                     f"alpha^2 + beta^2 = {p}^2 - 2 x {q} = {p*p-2*q}; (alpha beta)^2 = {q*q}.",
                     f"Value = {p*p-2*q}/{q*q} = {fmt(ans)}.")
        dis = [(F(p * p - 2 * q, q), "divided by alpha beta, not its square"), (F(p, q), "computed 1/alpha + 1/beta"), (F(p * p, q * q), "forgot the -2q term")]
        sub = "reciprocal squares of roots"
    else:
        ans = F(p ** 3 - 3 * p * q)
        stem = f"If alpha and beta are the roots of x^2 - {p}x + {q} = 0, find alpha^3 + beta^3."
        expl = steps(f"alpha + beta = {p}, alpha beta = {q}.",
                     "alpha^3 + beta^3 = (alpha + beta)^3 - 3 alpha beta (alpha + beta).",
                     f"= {p}^3 - 3 x {q} x {p} = {p**3} - {3*p*q} = {ans}.")
        dis = [(p ** 3, "forgot the correction term"), (p ** 3 - 3 * q, "dropped the (alpha + beta) factor"), (p ** 3 + 3 * p * q, "wrong sign")]
        sub = "sum of cubes of roots"
    return dict(subtopic=sub, stem=stem, answer=ans, unit="", dis=dis, expl=expl, concepts=["QA-ALG-01"], params=dict(p=p, q=q))


@verifier("quadratic")
def _ver_quad(pr, d):
    x = sp.Symbol("x")
    a, b = sp.solve(x ** 2 - pr["p"] * x + pr["q"], x)
    val = {"easy": a ** 2 + b ** 2, "medium": 1 / a ** 2 + 1 / b ** 2, "hard": a ** 3 + b ** 3}[d]
    return F(str(sp.nsimplify(sp.simplify(val))))


# ======================================================= Geometry
@template("right_triangle", "Geometry")
def _gen_geo(rng, d):
    base = rng.choice([(3, 4, 5), (5, 12, 13), (8, 15, 17), (7, 24, 25), (20, 21, 29)])
    k = rng.choice([1, 2, 3]) if d != "hard" else 1
    a, b, c = (k * t for t in base)
    if d == "easy":
        ans = F(a + b - c, 2)
        stem = f"A right triangle has legs of {a} cm and {b} cm. What is the radius of its inscribed circle?"
        expl = steps(f"Hypotenuse = sqrt({a}^2 + {b}^2) = {c} cm.", f"Inradius r = (a + b - c)/2 = ({a} + {b} - {c})/2 = {fmt(ans)} cm.")
        dis = [(F(c, 2), "gave the circumradius"), (F(a + b + c, 2), "gave the semi-perimeter"), (F(a * b, a + b + c), "used area/perimeter")]
        sub = "inradius"
    elif d == "medium":
        r, R = F(a + b - c, 2), F(c, 2)
        ans = R - r
        stem = (f"A right triangle has legs of {a} cm and {b} cm. By how many centimetres does the radius of its "
                f"circumscribed circle exceed the radius of its inscribed circle?")
        expl = steps(f"Hypotenuse = {c} cm, so the circumradius R = c/2 = {fmt(R)} cm.",
                     f"Inradius r = (a + b - c)/2 = {fmt(r)} cm.", f"R - r = {fmt(R)} - {fmt(r)} = {fmt(ans)} cm.")
        dis = [(R + r, "added the radii"), (F(c) - r, "used the hypotenuse as R"), (R, "returned R")]
        sub = "inradius vs circumradius"
    else:
        ans = F(a * b, c)
        stem = (f"The sides of a triangle are {a} cm, {b} cm and {c} cm. What is the length of the altitude drawn to "
                f"the longest side?")
        expl = steps(f"{a}^2 + {b}^2 = {a*a+b*b} = {c}^2, so the triangle is right-angled with hypotenuse {c}.",
                     f"Area = {a} x {b} / 2 = {fmt(F(a*b,2))} sq cm.",
                     f"Altitude to the hypotenuse = 2 x area / {c} = {a*b}/{c}" + ("" if fmt(ans) == f"{a*b}/{c}" else f" = {fmt(ans)}") + " cm.")
        dis = [(F(a * b, 2 * c), "forgot to double the area"), (F(a + b, 2), "averaged the legs"), (F(c, 2), "used the circumradius")]
        sub = "altitude on hypotenuse"
    return dict(subtopic=sub, stem=stem, answer=ans, unit="cm", dis=dis, expl=expl,
                concepts=["QA-GEO-01"] + (["QA-GEO-02"] if d == "hard" else []), params=dict(a=a, b=b, c=c))


@verifier("right_triangle")
def _ver_geo(pr, d):
    a, b = sp.Rational(pr["a"]), sp.Rational(pr["b"])
    c = sp.sqrt(a ** 2 + b ** 2) if d != "hard" else sp.Rational(pr["c"])
    s = (a + b + c) / 2
    area = sp.sqrt(s * (s - a) * (s - b) * (s - c))  # Heron
    r = area / s
    if d == "easy":
        return F(str(sp.nsimplify(r)))
    if d == "medium":
        R = a * b * c / (4 * area)
        return F(str(sp.nsimplify(R - r)))
    return F(str(sp.nsimplify(2 * area / c)))


# ======================================================= Permutations & combinations
@template("arrangements", "Permutations & Combinations")
def _gen_arr(rng, d):
    from collections import Counter
    word = rng.choice({"easy": ["BANANA", "LETTER", "COFFEE", "PEPPER", "ATTEND"],
                       "medium": ["ORANGE", "MANGO", "SQUARE", "PLANET", "MOTHER"],
                       "hard": ["ARRANGE", "BALLOON", "COLLEGE", "SUCCESS", "BOTTLE"]}[d])
    cnt = Counter(word)
    n = len(word)
    total = F(math.factorial(n), math.prod(math.factorial(v) for v in cnt.values()))
    rep = " x ".join(f"{v}!" for v in cnt.values() if v > 1) or "1"
    if d == "easy":
        ans = total
        stem = f"In how many distinct ways can the letters of the word {word} be arranged?"
        expl = steps(f"{word} has {n} letters with repetitions: " + ", ".join(f"{k} x{v}" for k, v in cnt.items() if v > 1) + ".",
                     f"Arrangements = {n}! / ({rep}) = {math.factorial(n)} / {math.factorial(n)//int(total)} = {fmt(ans)}.")
        dis = [(math.factorial(n), "ignored repeated letters"), (total * 2, "divided by too few factorials"), (total / 2 if total % 2 == 0 else total + 6, "over-divided")]
        sub = "repeated letters"
        params = dict(word=word, rule="all")
    elif d == "medium":
        vow = [ch for ch in word if ch in "AEIOU"]
        cons = [ch for ch in word if ch not in "AEIOU"]
        k = len(vow)
        ans = F(math.factorial(len(cons) + 1) * math.factorial(k))
        stem = f"In how many arrangements of the letters of the word {word} do all the vowels come together?"
        expl = steps(f"Vowels {''.join(vow)} form one block, so we arrange {len(cons)} consonants + 1 block = {len(cons)+1} units: {len(cons)+1}! = {math.factorial(len(cons)+1)}.",
                     f"Vowels inside the block can be arranged in {k}! = {math.factorial(k)} ways.",
                     f"Total = {math.factorial(len(cons)+1)} x {math.factorial(k)} = {fmt(ans)}.")
        dis = [(math.factorial(len(cons) + 1), "forgot internal vowel arrangements"), (math.factorial(n), "counted all arrangements"),
               (math.factorial(len(cons)) * math.factorial(k), "forgot to count the block as a unit")]
        sub = "vowels together"
        params = dict(word=word, rule="vowels_together")
    else:
        dup = next(ch for ch, v in cnt.items() if v == 2 and ch not in "AEIOU") if any(v == 2 and ch not in "AEIOU" for ch, v in cnt.items()) else next(ch for ch, v in cnt.items() if v == 2)
        cnt2 = cnt.copy(); cnt2[dup] = 1
        together = F(math.factorial(n - 1), math.prod(math.factorial(v) for v in cnt2.values()))
        ans = total - together
        stem = f"In how many arrangements of the letters of the word {word} are the two {dup}'s NOT next to each other?"
        expl = steps(f"Total arrangements = {n}! / ({rep}) = {fmt(total)}.",
                     f"Glue the two {dup}'s into one block: {n-1} units, arrangements = {fmt(together)}.",
                     f"Not together = {fmt(total)} - {fmt(together)} = {fmt(ans)}.")
        dis = [(total, "forgot to remove the together cases"), (together, "returned the together cases"), (math.factorial(n) - math.factorial(n - 1) * 2, "ignored repeated letters")]
        sub = "letters not together"
        params = dict(word=word, rule="not_together", letter=dup)
    return dict(subtopic=sub, stem=stem, answer=ans, unit="", dis=dis, expl=expl, concepts=["QA-PC-01"], params=params)


@verifier("arrangements")
def _ver_arr(pr, d):
    perms = set(itertools.permutations(pr["word"]))
    if pr["rule"] == "all":
        return F(len(perms))
    if pr["rule"] == "vowels_together":
        def ok(p):
            idx = [i for i, ch in enumerate(p) if ch in "AEIOU"]
            return idx[-1] - idx[0] + 1 == len(idx)
        return F(sum(1 for p in perms if ok(p)))
    L = pr["letter"]
    return F(sum(1 for p in perms if L + L not in "".join(p)))


@template("committee", "Permutations & Combinations")
def _gen_com(rng, d):
    m, w, r = rng.choice([(5, 4, 4), (6, 4, 4), (7, 5, 5), (6, 5, 4), (8, 4, 5)])
    C = math.comb
    if d == "easy":
        ans = F(C(m + w, r))
        stem = f"In how many ways can a team of {r} be selected from {m} men and {w} women?"
        expl = steps(f"Any {r} of the {m+w} people can be chosen.", f"C({m+w}, {r}) = {C(m+w, r)}.")
        dis = [(math.perm(m + w, r), "counted ordered selections"), (C(m, r) * C(w, r) if C(w, r) else C(m, r) + 1, "multiplied separate selections"), (C(m + w, r - 1), "chose one fewer member")]
        sub = "plain selection"
        params = dict(m=m, w=w, r=r, rule="any")
    elif d == "medium":
        ans = F(C(m + w, r) - C(m, r))
        stem = f"A team of {r} is to be formed from {m} men and {w} women. In how many ways can this be done if the team must include at least one woman?"
        expl = steps(f"Total selections = C({m+w}, {r}) = {C(m+w, r)}.", f"Selections with no woman = C({m}, {r}) = {C(m, r)}.",
                     f"At least one woman = {C(m+w, r)} - {C(m, r)} = {fmt(ans)}.")
        dis = [(C(m + w, r), "forgot to remove the all-men teams"), (w * C(m + w - 1, r - 1), "fixed one woman then chose freely (overcounts)"), (C(m, r), "returned the complement")]
        sub = "at least one"
        params = dict(m=m, w=w, r=r, rule="atleast1w")
    else:
        # at least two women and a particular man refuses to work with a particular woman
        tot = sum(C(m, r - k) * C(w, k) for k in range(2, min(w, r) + 1))
        both = sum(C(m - 1, r - k - 1) * C(w - 1, k - 1) for k in range(2, min(w, r - 1) + 1))
        ans = F(tot - both)
        stem = (f"A committee of {r} is to be formed from {m} men and {w} women so that it has at least two women. "
                f"One particular man, Ravi, refuses to serve on the committee if one particular woman, Meera, is on it. "
                f"In how many ways can the committee be formed?")
        expl = steps(f"Committees with at least two women = sum over k >= 2 of C({m}, {r}-k) x C({w}, k) = {tot}.",
                     f"Committees containing both Ravi and Meera with at least two women: fix both, then choose k-1 more women from {w-1} and the rest of the men from {m-1}: {both}.",
                     f"Valid committees = {tot} - {both} = {fmt(ans)}.")
        dis = [(tot, "ignored the restriction"), (tot - C(m + w - 2, r - 2), "removed Ravi+Meera teams without the two-women condition"), (both, "counted only the forbidden teams")]
        sub = "restricted committee"
        params = dict(m=m, w=w, r=r, rule="hard")
    return dict(subtopic=sub, stem=stem, answer=ans, unit="", dis=dis, expl=expl, concepts=["QA-PC-02"], params=params)


@verifier("committee")
def _ver_com(pr, d):
    people = [("M", i) for i in range(pr["m"])] + [("W", i) for i in range(pr["w"])]
    count = 0
    for team in itertools.combinations(people, pr["r"]):
        women = sum(1 for p in team if p[0] == "W")
        if pr["rule"] == "any":
            ok = True
        elif pr["rule"] == "atleast1w":
            ok = women >= 1
        else:
            ok = women >= 2 and not (("M", 0) in team and ("W", 0) in team)
        count += ok
    return F(count)


# ======================================================= Probability
@template("dice", "Probability")
def _gen_dice(rng, d):
    if d == "easy":
        s = rng.choice([5, 6, 8, 9, 10])
        ways = 6 - abs(s - 7)
        ans = F(ways, 36)
        stem = f"Two fair six-sided dice are rolled. What is the probability that the sum of the numbers shown is {s}?"
        expl = steps("There are 6 x 6 = 36 equally likely ordered outcomes.", f"Sum {s} occurs in 6 - |{s} - 7| = {ways} ways.", f"Probability = {ways}/36 = {fmt(ans)}.")
        dis = [(F(ways, 21), "used unordered outcomes"), (F(ways + 1, 36), "miscounted by one"), (F(1, 11), "assumed all sums equally likely")]
        return dict(subtopic="sum of two dice", stem=stem, answer=ans, unit="", dis=dis, expl=expl, concepts=["QA-PROB-01"], params=dict(dice=2, rule="eq", s=s))
    if d == "medium":
        ans = F(15, 36)
        stem = "Two fair six-sided dice are rolled. What is the probability that the sum of the numbers shown is a prime number?"
        expl = steps("Prime sums possible: 2, 3, 5, 7, 11.", "Ways: 1 + 2 + 4 + 6 + 2 = 15 out of 36.", f"Probability = 15/36 = {fmt(ans)}.")
        dis = [(F(5, 11), "treated the 11 possible sums as equally likely"), (F(13, 36), "missed sum 2"), (F(7, 18), "miscounted the prime sums")]
        return dict(subtopic="prime sum", stem=stem, answer=ans, unit="", dis=dis, expl=expl, concepts=["QA-PROB-01"], params=dict(dice=2, rule="prime"))
    s = rng.choice([9, 10, 11, 12])
    ways = sum(1 for t in itertools.product(range(1, 7), repeat=3) if sum(t) == s)
    ans = F(ways, 216)
    stem = f"Three fair dice are rolled. What is the probability that the sum of the numbers shown is {s}?"
    expl = steps("There are 6^3 = 216 ordered outcomes.",
                 f"Count solutions of a + b + c = {s} with 1 <= a, b, c <= 6: by stars and bars C({s-1}, 2) = {math.comb(s-1,2)}, minus cases where some die exceeds 6 = {math.comb(s-1,2) - ways}.",
                 f"Favourable = {ways}; probability = {ways}/216 = {fmt(ans)}.")
    dis = [(F(math.comb(s - 1, 2), 216), "did not remove cases with a die above 6"), (F(ways, 56), "used unordered outcomes"), (F(1, 16), "assumed 16 equally likely sums")]
    return dict(subtopic="sum of three dice", stem=stem, answer=ans, unit="", dis=dis, expl=expl, concepts=["QA-PROB-01", "QA-PC-02"], params=dict(dice=3, rule="eq", s=s))


@verifier("dice")
def _ver_dice(pr, d):
    outs = list(itertools.product(range(1, 7), repeat=pr["dice"]))
    if pr["rule"] == "eq":
        fav = sum(1 for t in outs if sum(t) == pr["s"])
    else:
        fav = sum(1 for t in outs if sp.isprime(sum(t)))
    return F(fav, len(outs))


# ======================================================= Progressions
@template("ap_sum", "Progressions")
def _gen_ap(rng, d):
    a, dd = rng.choice([(3, 4), (5, 2), (2, 3), (7, 4), (4, 6), (1, 2)])
    if d == "easy":
        n = rng.choice([15, 20, 25, 30])
        ans = F(n * (2 * a + (n - 1) * dd), 2)
        stem = f"Find the sum of the first {n} terms of the arithmetic progression {a}, {a+dd}, {a+2*dd}, ..."
        expl = steps(f"a = {a}, d = {dd}, n = {n}.", f"S = n/2 (2a + (n-1)d) = {n}/2 x ({2*a} + {(n-1)*dd}) = {fmt(ans)}.")
        dis = [(F(n * (2 * a + n * dd), 2), "used n instead of n-1"), (a + (n - 1) * dd, "gave the nth term"), (n * (a + (n - 1) * dd), "multiplied n by the last term")]
        return dict(subtopic="sum of AP", stem=stem, answer=ans, unit="", dis=dis, expl=expl, concepts=["QA-PROG-01"], params=dict(a=a, d=dd, n=n, rule="sum"))
    n = rng.choice([10, 12, 14, 16])
    S = n * (2 * a + (n - 1) * dd) // 2
    if d == "medium":
        stem = f"How many terms of the arithmetic progression {a}, {a+dd}, {a+2*dd}, ... must be added to get a sum of {S}?"
        expl = steps(f"S = n/2 (2 x {a} + (n-1) {dd}) = {S}.",
                     f"This gives {dd}n^2 + {2*a-dd}n - {2*S} = 0.",
                     f"The positive integer root is n = {n} (the other root is negative).")
        dis = [(n + 1, "off by one"), (n - 2, "solved with the wrong sign"), (n * 2, "forgot the factor 1/2")]
        return dict(subtopic="number of terms", stem=stem, answer=F(n), unit="", dis=dis, expl=expl, concepts=["QA-PROG-01"], params=dict(a=a, d=dd, S=S, rule="n"), qtype="TITA")
    # hard: sum of all terms between L and U that are in the AP
    L, U = 100, 300
    terms = [a + k * dd for k in range(0, 400) if L <= a + k * dd <= U]
    ans = F(sum(terms))
    first, last, cnt = terms[0], terms[-1], len(terms)
    stem = (f"Consider the arithmetic progression {a}, {a+dd}, {a+2*dd}, ... What is the sum of all its terms that lie "
            f"between {L} and {U} (both inclusive)?")
    expl = steps(f"Terms are of the form {a} + {dd}k. The first term >= {L} is {first} and the last term <= {U} is {last}.",
                 f"Number of such terms = ({last} - {first})/{dd} + 1 = {cnt}.",
                 f"Sum = {cnt}/2 x ({first} + {last}) = {fmt(ans)}.")
    dis = [(F(cnt + 1, 2) * (first + last), "counted one extra term"), (F(cnt, 2) * (L + U), "used the interval end-points"), (F(cnt - 1, 2) * (first + last), "dropped one term")]
    return dict(subtopic="AP terms in a range", stem=stem, answer=ans, unit="", dis=dis, expl=expl, concepts=["QA-PROG-01"], params=dict(a=a, d=dd, L=L, U=U, rule="range"), qtype="TITA")


@verifier("ap_sum")
def _ver_ap(pr, d):
    a, dd = pr["a"], pr["d"]
    if pr["rule"] == "sum":
        return F(sum(a + k * dd for k in range(pr["n"])))
    if pr["rule"] == "n":
        s, k = 0, 0
        while s < pr["S"]:
            s += a + k * dd
            k += 1
        return F(k) if s == pr["S"] else F(-1)
    return F(sum(t for t in (a + k * dd for k in range(10_000)) if pr["L"] <= t <= pr["U"]))


# ======================================================= Averages
@template("averages", "Averages")
def _gen_avgs(rng, d):
    if d == "easy":
        n, avg, old, delta = rng.choice([(10, 25, 30, 1), (8, 40, 35, 2), (12, 18, 20, 1), (15, 30, 45, 2)])
        ans = F(old + n * delta)
        stem = f"The average of {n} numbers is {avg}. When one of the numbers, {old}, is replaced by a new number, the average rises to {avg+delta}. What is the new number?"
        expl = steps(f"The total rises by {n} x {delta} = {n*delta}.", f"New number = {old} + {n*delta} = {fmt(ans)}.")
        dis = [(old + delta, "added only the change in average"), (avg + delta, "returned the new average"), (old + n * delta + avg - old if avg != old else old - n * delta, "replaced around the average")]
        return dict(subtopic="replacement", stem=stem, answer=ans, unit="", dis=dis, expl=expl, concepts=["QA-AVG-01"], params=dict(n=n, avg=avg, old=old, delta=delta, rule="replace"), qtype="TITA")
    if d == "medium":
        n, avg, newavg, k = rng.choice([(20, 15, 16, 4), (30, 40, 42, 6), (25, 12, 13, 5), (40, 50, 49, 8)])
        # k new members join, average becomes newavg; find average of the new members
        ans = F((n + k) * newavg - n * avg, k)
        stem = (f"The average age of {n} members of a club is {avg} years. When {k} new members join, the average age of all "
                f"members becomes {newavg} years. What is the average age of the new members?")
        expl = steps(f"Old total = {n} x {avg} = {n*avg}.", f"New total = {n+k} x {newavg} = {(n+k)*newavg}.",
                     f"New members' total = {(n+k)*newavg} - {n*avg} = {(n+k)*newavg - n*avg}; average = {(n+k)*newavg - n*avg}/{k} = {fmt(ans)}.")
        dis = [(newavg + (newavg - avg) * n, "added total increase to new average"), (F((n + k) * newavg - n * avg), "returned the total, not the average"), (2 * newavg - avg, "extrapolated linearly")]
        return dict(subtopic="new members", stem=stem, answer=ans, unit="years", dis=dis, expl=expl, concepts=["QA-AVG-01"], params=dict(n=n, avg=avg, newavg=newavg, k=k, rule="join"))
    # hard: weighted averages of two sections with a correction
    n1, a1, n2, a2, wrong, right = rng.choice([(30, 60, 20, 70, 48, 84), (25, 72, 15, 64, 39, 93), (40, 55, 10, 80, 26, 62)])
    ans = F(n1 * a1 + n2 * a2 - wrong + right, n1 + n2)
    stem = (f"Section A has {n1} students with an average score of {a1} and Section B has {n2} students with an average score of {a2}. "
            f"Later it is found that one score in Section A was recorded as {wrong} instead of {right}. What is the correct combined average of both sections?")
    expl = steps(f"Combined total as recorded = {n1} x {a1} + {n2} x {a2} = {n1*a1 + n2*a2}.",
                 f"Correction adds {right} - {wrong} = {right-wrong}, giving {n1*a1 + n2*a2 + right - wrong}.",
                 f"Correct average = {n1*a1 + n2*a2 + right - wrong} / {n1+n2} = {fmt(ans)}.")
    dis = [(F(a1 + a2, 2), "averaged the two averages"), (F(n1 * a1 + n2 * a2, n1 + n2), "ignored the correction"), (F(n1 * a1 + n2 * a2 + right - wrong, n1), "divided by Section A size")]
    return dict(subtopic="weighted average with correction", stem=stem, answer=ans, unit="", dis=dis, expl=expl, concepts=["QA-AVG-01"], params=dict(n1=n1, a1=a1, n2=n2, a2=a2, wrong=wrong, right=right, rule="weighted"))


@verifier("averages")
def _ver_avgs(pr, d):
    if pr["rule"] == "replace":
        nums = [F(pr["avg"])] * pr["n"]
        nums[0] = F(pr["old"])
        nums[1] += F(pr["avg"]) - pr["old"]  # keep the original sum
        x = sp.Symbol("x")
        new_sum = sum(nums[1:]) + x
        return F(str(sp.solve(sp.Eq(new_sum / pr["n"], pr["avg"] + pr["delta"]), x)[0]))
    if pr["rule"] == "join":
        y = sp.Symbol("y")
        return F(str(sp.solve(sp.Eq((pr["n"] * pr["avg"] + pr["k"] * y) / (pr["n"] + pr["k"]), pr["newavg"]), y)[0]))
    scores = [F(pr["a1"])] * pr["n1"] + [F(pr["a2"])] * pr["n2"]
    scores[0] += pr["right"] - pr["wrong"]
    return sum(scores) / len(scores)


# ======================================================= public API
def generate(template_name: str, difficulty: str, seed: int, qid: str) -> Question:
    t = TEMPLATES[template_name]
    rng = random.Random(f"{template_name}:{difficulty}:{seed}")
    g = t.gen(rng, difficulty)
    qtype = g.get("qtype", "MCQ")
    ans = g["answer"]
    meta: dict[str, Any] = {"template": template_name, "seed": seed}
    if qtype == "MCQ":
        options, label, rationale = build_options(rng, ans, g["dis"], g.get("unit", ""), g.get("prefix", ""),
                                                  max_value=g.get("max_value"))
        answer = label
        meta["distractor_rationale"] = rationale
    else:
        options, answer = {}, fmt(ans)
    expl = g["expl"]
    if qtype == "MCQ":
        traps = [f"{lab} ({options[lab]}) - {why}" for lab, why in meta["distractor_rationale"].items()
                 if why not in ("correct", "numeric perturbation of the answer", "adjacent integer", "plausible remainder")]
        if traps:
            expl += "\nWhy not the others: " + "; ".join(traps) + "."
    expl += f"\nAnswer: {fmt(ans, g.get('unit',''), g.get('prefix',''))}" + (f" (option {answer})" if qtype == "MCQ" else "")
    return Question(
        id=qid, section="QA", topic=t.topic, subtopic=g["subtopic"], difficulty=difficulty, question_type=qtype,
        stem=g["stem"] if qtype == "MCQ" else g["stem"] + " (Type in your answer.)",
        options=options, answer=answer, explanation=expl, concepts=g["concepts"], generator="template:quant",
        verification={"kind": "quant_template", "template": template_name, "params": g["params"],
                      "answer_value": str(F(ans)), "unit": g.get("unit", ""), "prefix": g.get("prefix", "")},
        metadata=meta,
    )


def verify_value(template_name: str, params: dict, difficulty: str) -> F:
    return TEMPLATES[template_name].verify(params, difficulty)
