"""Side-discharge condensers that pair with a gas furnace and cased coil: published data for many models, and the worst case of
the ones that can go in the bay under 390's rear deck. The bay (M-201, M-202) is designed to that worst case, so any unit that fits
inside it can be bought without changing the drawings.

Sources: manufacturer submittals, installation manuals and data books, and distributor listings, read in Nov 2026 (most through search
extracts; the Mitsubishi, LG and Samsung figures from the documents themselves). None = not published in a source that was seen.
Sizes in inches, weights in lb. Clearances are the maker's minimums for the case that matches the bay where given.
"""
import math

# status: "use" = in the worst case; otherwise the reason it is left out
R410 = "R-410A: no new installs after 1 Jan 2026 (EPA)"
NODECK = "maker limits the overhang above it: no deck over it"
UNVER = "search extract only, not confirmed"

UNITS = [
    # ---- R-454B / R-32, a deck over the unit allowed by the maker
    dict(brand="Daikin", model="Fit DC6VSS1810A / 2410A", ref="R-32", tons=(1.5, 2), W=36.625, H=27.375, D=13.75, wt=119, deck="yes",
         rear=4, front=70, facing=None, above=None, between=20, service=None, side=None, eer2=12.0, cfm=None, cfm_t=None,
         mca={1.5: 12.8, 2: 16.8}, mocp={1.5: 15, 2: 20}, tmax=115, dba=45, status="use",
         note="closed top allowed; a wall in front 35 in. min. unless no taller than the unit; 70 in. in the Fit family manual"),
    dict(brand="Goodman", model="GXV6SS1810 / 2410", ref="R-32", tons=(1.5, 2), W=36.625, H=27.375, D=13.75, wt=119, deck="yes",
         rear=4, front=70, facing=None, above=None, between=20, service=None, side=None, eer2=None, cfm=None, cfm_t=None,
         mca={1.5: 12.8, 2: 16.8}, mocp={1.5: 15, 2: 20}, tmax=None, dba=61, status="use", note="the same cabinet as the Daikin Fit"),
    dict(brand="Samsung", model="Hylex AC024FCUDCG / FCUPCG", ref="R-454B", tons=(2,), W=37.0, H=39.3125, D=13.0, wt=163, deck="yes",
         rear=11.81, front=78.74, facing=118.11, above=59.06, between=23.62, service=23.62, side=11.81, eer2=10.1, cfm=2684, cfm_t=2,
         mca={2: 24.1}, mocp={2: 30}, tmax=122, dba=50, status="use",
         note="roof allowed: 23.6 in. above with the front open, 59 in. above and 78.7 in. in front with a wall in front; figures from the R-410A Hylex data book"),
    # ---- R-454B / R-32, the maker's rule for a deck not found
    dict(brand="Bosch", model="IDS Edge BOHA-24RTB-M18S", ref="R-454B", tons=(2,), W=39.2, H=28.0, D=16.8, wt=251.8, deck="?",
         rear=None, front=None, facing=None, above=None, between=None, service=None, side=None, eer2=11.0, cfm=None, cfm_t=None,
         mca={}, mocp={2: 25}, tmax=None, dba=56, status="use", note="weight is a retailer figure (may be shipping)"),
    dict(brand="Carrier", model="37MURAQ18AA3", ref="R-454B", tons=(1.5,), W=31.69, H=21.81, D=12.99, wt=77.2, deck="?",
         rear=None, front=None, facing=None, above=None, between=None, service=None, side=None, eer2=11.0, cfm=None, cfm_t=None,
         mca={}, mocp={}, tmax=130, dba=55, status="use", note="with the 45MULAQ furnace coil"),
    dict(brand="Carrier", model="37MURAQ24AA3", ref="R-454B", tons=(2,), W=35.04, H=26.5, D=13.46, wt=102.3, deck="?",
         rear=None, front=None, facing=None, above=None, between=None, service=None, side=None, eer2=10.0, cfm=None, cfm_t=None,
         mca={}, mocp={}, tmax=130, dba=55, status="use", note="EER2 10 to 13 (retailer): low end used"),
    dict(brand="Trane", model="5HPL5024 (Choice 16 LP)", ref="R-454B", tons=(2,), W=31.0, H=39.0, D=17.0, wt=135, deck="?",
         rear=None, front=None, facing=None, above=None, between=None, service=None, side=None, eer2=None, cfm=None, cfm_t=None,
         mca={}, mocp={}, tmax=None, dba=None, status="use", note="31 x 39 x 17 published without saying which is which"),
    dict(brand="Rheem", model="RD16AY24AJVCA", ref="R-454B", tons=(2,), W=40.4, H=31.8, D=19.8, wt=128, deck="?",
         rear=None, front=None, facing=None, above=None, between=None, service=24, side=None, eer2=None, cfm=2350, cfm_t=2,
         mca={2: 15}, mocp={2: 25}, tmax=None, dba=None, status="use", note="service side 24 in."),
    dict(brand="Gree", model="Flexx Ultra FXU36 + FXA24C32AH coil", ref="R-32", tons=(2,), W=39.0, H=37.8125, D=14.5625, wt=187.4, deck="?",
         rear=None, front=None, facing=None, above=None, between=None, service=None, side=None, eer2=None, cfm=None, cfm_t=None,
         mca={2: 27.7}, mocp={2: 30}, tmax=129, dba=61, status="use", note="the 2 ton system uses the 36k outdoor unit"),
    dict(brand="MrCool", model="Universal 2nd gen UHP18024-O", ref="R-454B", tons=(2,), W=35.04, H=26.5, D=13.46, wt=102.3, deck="?",
         rear=None, front=None, facing=None, above=None, between=None, service=None, side=None, eer2=None, cfm=None, cfm_t=None,
         mca={2: 19}, mocp={2: 20}, tmax=None, dba=59, status="use", note="Midea-built, with the MCMP cased coil"),
    dict(brand="Midea", model="EVOX MO1HE-H18B-2A", ref="R-454B", tons=(1.5,), W=35.0, H=26.5, D=13.5, wt=None, deck="?",
         rear=12, front=None, facing=None, above=None, between=None, service=None, side=None, eer2=11.7, cfm=None, cfm_t=None,
         mca={1.5: 16}, mocp={1.5: 20}, tmax=122, dba=56.5, status="use", note="with the MAAHE A-coil"),
    dict(brand="Midea", model="EVOX MO1HE-H24B-2A", ref="R-454B", tons=(2,), W=35.0, H=26.5, D=13.5, wt=102, deck="?",
         rear=None, front=20, facing=None, above=None, between=None, service=None, side=None, eer2=10.0, cfm=1766, cfm_t=2,
         mca={2: 19}, mocp={2: 20}, tmax=122, dba=60, status="use", note="front 20 in. is for an open front"),
    dict(brand="ACiQ / Senville", model="ACiQ-24-HPD, SENDC-24 (Midea)", ref="R-454B", tons=(2,), W=35.04, H=26.5, D=13.46, wt=102.3, deck="?",
         rear=None, front=20, facing=None, above=None, between=None, service=None, side=None, eer2=10.0, cfm=1766, cfm_t=2,
         mca={2: 19}, mocp={2: 20}, tmax=None, dba=60, status="use", note="the same unit as the Midea EVOX"),
    dict(brand="Cooper & Hunter", model="XQ24-230VO", ref="R-454B", tons=(2,), W=None, H=None, D=None, wt=None, deck="?",
         rear=None, front=None, facing=None, above=None, between=None, service=None, side=None, eer2=None, cfm=None, cfm_t=None,
         mca={}, mocp={}, tmax=None, dba=None, status="use", note="EER 10 published, not said to be EER2; no size found"),
    # ---- R-454B / R-32, the maker does not allow a deck over it
    dict(brand="Lennox", model="EL18KSLV-024", ref="R-454B", tons=(2,), W=40.19, H=30.0, D=17.13, wt=137, deck="no",
         rear=4, front=14, facing=None, above=None, between=4, service=30, side=None, eer2=11.7, cfm=3000, cfm_t=2,
         mca={}, mocp={2: 30}, tmax=None, dba=54, status=NODECK, note="soffit overhang 36 in. max."),
    dict(brand="Mitsubishi", model="PUZ / PUY-AH24NL + PAA-AA18NL / AA24NL", ref="R-454B", tons=(1.5, 2), W=37.41, H=37.125, D=14.0, wt=155, deck="no",
         rear=12, front=40, facing=79, above=40, between=0.41, service=None, side=8, eer2=12.0, cfm=1940, cfm_t=2,
         mca={1.5: 22, 2: 22}, mocp={1.5: 37, 2: 37}, tmax=115, dba=49, status=NODECK, note="overhang 12 to 20 in. deep max., 40 in. above"),
    dict(brand="Mitsubishi", model="SUZ-AK24NLHZ + PAA-AA18NL / AA24NL", ref="R-454B", tons=(1.5, 2), W=41.34, H=52.67, D=14.0, wt=231, deck="no",
         rear=20, front=60, facing=120, above=60, between=0.41, service=None, side=12, eer2=11.7, cfm=3740, cfm_t=2,
         mca={1.5: 24, 2: 24}, mocp={1.5: 39, 2: 39}, tmax=115, dba=52, status=NODECK, note="two fans; overhang 12 to 20 in. deep max."),
    dict(brand="LG", model="KUSXA181A / 241A + LKMMA coil", ref="R-32", tons=(1.5, 2), W=37.41, H=32.84, D=13.0, wt=141.8, deck="no",
         rear=12, front=20, facing=79, above=40, between=24, service=24, side=12, eer2=11.0, cfm=2048, cfm_t=2,
         mca={1.5: 19.1, 2: 19.1}, mocp={1.5: 30, 2: 30}, tmax=118, dba=51, status=NODECK, note="40 17/32 in. wide with the valves; overhang 20 in. max."),
    dict(brand="LG", model="KUSXB181A / 241A + LKMMA coil", ref="R-32", tons=(1.5, 2), W=37.41, H=32.84, D=13.0, wt=136, deck="no",
         rear=12, front=20, facing=79, above=40, between=24, service=24, side=12, eer2=11.5, cfm=2048, cfm_t=2,
         mca={1.5: 16, 2: 16}, mocp={1.5: 25, 2: 25}, tmax=118, dba=48, status=NODECK, note="overhang 20 in. max."),
    dict(brand="Trane", model="5HCL9024 (cold-climate LP)", ref="R-454B", tons=(2,), W=None, H=52.7, D=None, wt=None, deck="?",
         rear=None, front=None, facing=None, above=None, between=None, service=None, side=None, eer2=None, cfm=None, cfm_t=None,
         mca={2: 24}, mocp={2: 39}, tmax=None, dba=None, status=UNVER, note="two-fan cabinet"),
    # ---- R-410A, for reference
    dict(brand="Daikin", model="DX17VSS181 / 241 (AC)", ref="R-410A", tons=(1.5, 2), W=36.625, H=27.375, D=13.75, wt=112, deck="yes",
         rear=4, front=None, facing=None, above=20, between=None, service=None, side=None, eer2=12.0, cfm=None, cfm_t=None,
         mca={1.5: 12.7, 2: 17.4}, mocp={1.5: 15, 2: 20}, tmax=None, dba=67, status=R410, note="20 in. above under a fixed object"),
    dict(brand="Daikin", model="DZ6VSA1810A / 2410A (heat pump)", ref="R-410A", tons=(1.5, 2), W=36.625, H=27.375, D=13.75, wt=122, deck="yes",
         rear=4, front=35, facing=None, above=None, between=None, service=None, side=None, eer2=None, cfm=None, cfm_t=None,
         mca={1.5: 14.6, 2: 18.8}, mocp={1.5: 15, 2: 20}, tmax=None, dba=None, status=R410, note=""),
    dict(brand="Mitsubishi", model="PUZ / PUY-A24NHA7 + PAA-A18 / A24", ref="R-410A", tons=(1.5, 2), W=37.41, H=37.125, D=13.0, wt=153, deck="no",
         rear=8, front=40, facing=79, above=40, between=0.41, service=None, side=4, eer2=12.0, cfm=1940, cfm_t=2,
         mca={1.5: 19, 2: 19}, mocp={1.5: 26, 2: 26}, tmax=115, dba=47, status=R410, note="also no deck over it"),
    dict(brand="Mitsubishi", model="PUZ-HA24NHA1 + PAA-A24BA1", ref="R-410A", tons=(2,), W=37.41, H=37.125, D=14.19, wt=190, deck="no",
         rear=8, front=40, facing=79, above=40, between=1, service=None, side=4, eer2=10.5, cfm=1940, cfm_t=2,
         mca={2: 17}, mocp={2: 27}, tmax=115, dba=52, status=R410, note="Hyper-Heat"),
    dict(brand="LG", model="LUU189HV + PACCMB00A kit", ref="R-410A", tons=(1.5,), W=37.41, H=32.84, D=13.0, wt=129, deck="no",
         rear=12, front=20, facing=79, above=40, between=24, service=24, side=12, eer2=None, cfm=2048, cfm_t=1.5,
         mca={1.5: 20}, mocp={1.5: 30}, tmax=118, dba=48, status=R410, note=""),
    dict(brand="Samsung", model="Hylex AC024BXUPCH/AA", ref="R-410A", tons=(2,), W=37.0, H=39.3125, D=13.0, wt=163, deck="yes",
         rear=11.81, front=78.74, facing=118.11, above=59.06, between=23.62, service=23.62, side=11.81, eer2=10.1, cfm=2684, cfm_t=2,
         mca={2: 24.1}, mocp={2: 30}, tmax=125, dba=50, status=R410, note=""),
    dict(brand="Trane", model="4TWL9024 (XV19 LP)", ref="R-410A", tons=(2,), W=47.0, H=36.75, D=17.5, wt=None, deck="?",
         rear=None, front=None, facing=None, above=None, between=None, service=None, side=None, eer2=None, cfm=2400, cfm_t=2,
         mca={2: 19.1}, mocp={2: 25}, tmax=None, dba=55, status=R410, note="size may be the shipping carton"),
    dict(brand="Trane", model="4TTL6018 / 6024 (XR16 LP)", ref="R-410A", tons=(1.5, 2), W=None, H=None, D=None, wt=145, deck="?",
         rear=6, front=20, facing=None, above=None, between=None, service=36, side=None, eer2=None, cfm=None, cfm_t=None,
         mca={}, mocp={}, tmax=115, dba=None, status=R410, note="only the carton size found"),
    dict(brand="York", model="HMH72B241S (HMH7)", ref="R-410A", tons=(2,), W=33.875, H=26.375, D=12.25, wt=112, deck="yes",
         rear=8, front=None, facing=None, above=None, between=None, service=12, side=None, eer2=10.5, cfm=None, cfm_t=None,
         mca={2: 15}, mocp={2: 25}, tmax=None, dba=54, status=R410, note="'can be installed under decks'"),
    dict(brand="Gree", model="Flexx FLEXX36HP230V1AO + FLEXX24C", ref="R-410A", tons=(2,), W=37.0, H=32.25, D=18.125, wt=217, deck="?",
         rear=None, front=None, facing=None, above=None, between=None, service=None, side=None, eer2=None, cfm=None, cfm_t=None,
         mca={2: 24}, mocp={2: 35}, tmax=129, dba=55, status=R410, note=""),
    dict(brand="MrCool", model="Universal 1st gen MDUO18024036", ref="R-410A", tons=(2,), W=37.0, H=32.3, D=18.1, wt=156, deck="?",
         rear=11.81, front=None, facing=None, above=None, between=19.69, service=None, side=3.94, eer2=12.0, cfm=None, cfm_t=None,
         mca={}, mocp={2: 20}, tmax=None, dba=None, status=R410, note=""),
    dict(brand="ACiQ", model="ACiQ-24-EHPB", ref="R-410A", tons=(2,), W=37.24, H=31.89, D=16.14, wt=145.5, deck="yes",
         rear=12, front=79, facing=None, above=24, between=None, service=24, side=12, eer2=10.5, cfm=3000, cfm_t=2,
         mca={2: 19}, mocp={2: 30}, tmax=None, dba=64, status=R410, note="CFM 1,765 on a retailer page"),
]

SOURCES = ("Daikin SS-DC6VS, SS-DZ6VS spec sheets and Fit installation manuals (backend.daikincomfort.com, manualslib); Goodman GXV6SS listings; "
           "Mitsubishi PAA + PUZ/PUY/SUZ submittals and installation manuals (enter.mehvac.com, metuspublicassets); LG KUSXA/KUSXB/LKMMA "
           "submittals and LG engineering manual (supplyhouse product files); Samsung Hylex technical data book and 2026 R-454B brochure; "
           "Bosch IDS Edge (gemaire, AHRI 218470797); Carrier 37MURA installation manual; Trane product data ODR-PSD036B and 22-1931; "
           "Lennox EHB EL18KSLV; Rheem RD16AY spec sheet; York HMH7 technical guide; Gree Flexx and Flexx Ultra submittals; MrCool and ACiQ "
           "submittals and manuals; Midea EVOX submittals; distributor listings for weights and ratings.")


def worst():
    """The worst case of every figure over the units that can go in the bay (status 'use'), and which unit sets it."""
    U = [u for u in UNITS if u["status"] == "use"]
    def mx(k):
        c = [(u[k], u) for u in U if u.get(k) is not None]; v, u = max(c, key=lambda t: t[0]); return v, [x["brand"] + " " + x["model"].split(" (")[0] for vv, x in c if vv == v]
    def mn(k):
        c = [(u[k], u) for u in U if u.get(k) is not None]; v, u = min(c, key=lambda t: t[0]); return v, [x["brand"] + " " + x["model"].split(" (")[0] for vv, x in c if vv == v]
    E = {k: mx(k) for k in ("W", "H", "D", "wt", "rear", "front", "facing", "above", "between", "service", "side", "tmax")}
    E["eer2"] = mn("eer2"); E["tmax"] = mn("tmax")
    per = [(u["cfm"] / u["cfm_t"], u) for u in U if u["cfm"]]
    hi = max(per, key=lambda t: t[0]); lo = min(per, key=lambda t: t[0])
    E["cfm_ton_hi"] = (hi[0], [hi[1]["brand"] + " " + hi[1]["model"].split(" (")[0]]); E["cfm_ton_lo"] = (lo[0], [lo[1]["brand"] + " " + lo[1]["model"].split(" (")[0]])
    for t in (1.5, 2):
        m = [(u["mca"][t], u) for u in U if t in u["mca"]]; o = [(u["mocp"][t], u) for u in U if t in u["mocp"]]
        a = max(m, key=lambda x: x[0]); bb = max(o, key=lambda x: x[0])
        E[f"mca{t:g}"] = (a[0], [a[1]["brand"] + " " + a[1]["model"].split(" (")[0]]); E[f"mocp{t:g}"] = (bb[0], [bb[1]["brand"] + " " + bb[1]["model"].split(" (")[0]])
    return E


def breaker(mocp):
    """Next standard breaker at or below the worst maximum overcurrent rating (the nameplate of the unit bought governs)."""
    return max(s for s in (15, 20, 25, 30, 35, 40) if s <= mocp)


if __name__ == "__main__":
    E = worst()
    for k, (v, who) in E.items(): print(f"{k:12s} {v:8.2f}  {', '.join(who)}")
