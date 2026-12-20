# Equipment and appliance sizes in the 3D model, checked against real products (9 Dec 2026)

Each item is modelled at the published size of one real, currently sold model of the class the drawing sets call for.
The model named is a size reference ("e.g."), not a purchase decision. Sizes are inches, W x D x H unless noted.
Sources are the maker's spec sheet or a distributor or retailer page that reproduces it. The pages were read through search results, not opened directly, so confirm the exact unit's spec sheet before ordering.

## Mechanical and electrical (exporter table: `src/equipment.py`)

| Tag | Reference model | Was in the model | Now | Source |
|---|---|---|---|---|
| F-1, F-2 (441) | Carrier Performance 96, 59TP6 040, 14 in. class, multipoise (upflow or downflow) | 14 x 29.5 x 34.8 | 14-3/16 x 29-1/2 x 35 | [Carrier 59TP6C product data](https://www.shareddocs.com/hvac/docs/1009/Public/02/59TP6C-04PD.pdf) |
| F-A (390) | Daikin DM96VC, 40k (same 17.5 in. cabinet as the 0603BN listed) | 17.5 x 29 x 34.5, coil 24 | 17-1/2 x 28-3/4 x 34-1/2, coil 22 | [Johnstone Supply](https://www.johnstonesupply.com/product-view?pID=L93-142) |
| F-B (390) | Goodman GR9T960403AN | 14.2 x 29 x 34.5, coil 24 | 14 x 28-3/4 x 34-1/2, coil 22 | [AC Wholesalers](https://www.acwholesalers.com/Goodman-GR9T960403AN/p157294.html), [HVACDirect](https://hvacdirect.com/40-000-btu-96-afue-2-stage-goodman-gas-furnace-upflow-horizontal-gr9t960403an.html) |
| F-C (390) | Daikin DM97MC, smallest size (17.5 in. cabinet) | 17.5 x 29 x 34.5, coil 24 | 17-1/2 x 28-7/8 x 34-1/2, coil 22 | [Daikin DM97MC spec sheet](https://backend.daikincomfort.com/docs/default-source/product-documents/residential/specifications/ss-dm97mc.pdf) |
| Cased coils (390) | Goodman CAPTA2422A3 (14 in.) / CAPTA3022B3 (17.5 in.) | 24 high | 22 high, 21 deep | [Goodman A-coil spec sheet](https://apps.goodmanmfg.com/brochures/files/66b6840011896SS-ACoil-R32.pdf) |
| WH-1, WH-2, WH-A, WH-B, WH-C | Owner 12 Dec 2026: a store model, A.O. Smith Signature 500 G6-PDT5045NV (Lowe's), 50 gal power direct vent, 45,000 Btu/h, or equal (Richmond 6G50PDV40, Home Depot). Size still modelled as the GPDX-50L below: confirm the store model's diameter (22 in. max.) and height | tank top 60 in. off the floor incl. 6 in. stand (a 54 in. tank) | 22 dia., tank 60-1/4 high, blower top 69 in.; on the 6 in. stand: tank top 66-1/4, blower top 75 | [A.O. Smith GPDX-50L](https://www.hotwater.com/products/power-direct-vent-proline-xe/gpdx-50l-300/100304437.html) |
| DH-1 (441 basement) | Santa Fe Compact70, 70 pints/day, hanging kit 4036695 | 12 x 30 x 15, 6 in. collar | 12 W x 21 L x 12 H, 8 in. collar + 8 x 6 in. reducer into the trunk top; hangs about 3 in. below the joists | [Santa Fe Compact70 data sheet](https://www.domyown.com/msds/SF-Compact70-Data-Sheet.pdf), [SupplyHouse](https://www.supplyhouse.com/Santa-Fe-4044110-Compact70-Compact-Dehumidifier) |
| P-1, P-2, P-A, P-B, P-C | Square D Homeline HOM4080M200PC, 200 A, 40 space | 14.25 x 34 high | 14.25 W x 39.37 H x 3.75 D | [Home Depot](https://www.homedepot.com/p/204836375), [Standard Electric](https://www.standardelectricsupply.com/Square-D-HOM4080M200PC-Homeline-Main-Breaker-Loadcenter) |
| SP-B (441 basement) | Square D Homeline HOM2040M100PC, 100 A, 20 space | 14.25 x 24 high | 14.25 W x 20.92 H x 3.75 D | [Standard Electric](https://www.standardelectricsupply.com/Square-D-HOM2040M100PC-Homeline-Main-Breaker-Loadcenter) |
| W/D-A (390, stacked) | LG WM3400CW washer + DLE3400W dryer on the stacking kit | 27 x 31 x 76.75 | 27 x 30-1/4 x 77-11/16 (39 + 38-11/16) | [LG WM3400CW spec sheet](https://www.lg.com/us/support/products/documents/WM3400CW_Spec_Sheet.pdf), [LG DLE3400W](https://www.lg.com/ca_en/dryers/lg-dle3400w) |

## Appliances and fixtures (builders: `src/pano_furnish.py`)

| Item | Reference model | Was | Now | Source |
|---|---|---|---|---|
| Refrigerator, 30 in. top freezer | Whirlpool WRT318FZDM | 29.3 W x 66.6 H | 29-3/4 W, case 65-3/8, hinge cap 65-7/8; doors 2-1/2 deep | [Whirlpool dimension guide (AJ Madison)](https://assets.ajmadison.com/ajmadison/itemdocs/Dimension_Guide_-_REV.pdf) |
| Range, 30 in. electric | GE JB645RKSS | cooktop 35.6 in. | cooktop 36 in.; 29-7/8 W, 25-1/2 deep + handle | [AJ Madison](https://www.ajmadison.com/cgi-bin/ajmadison/JB645RKSS.html), [GE quick specs](https://static.pcrichard.com/docs/JB645RKSS_Quick_Specs.pdf) |
| Dishwasher, 24 in. | Bosch 300 SHE53C85N | unchanged (matches) | 23-9/16 W x 33-7/8 H x 23-3/4 D | [Bosch](https://www.bosch-home.com/us/en/product/SHE53C85N) |
| Microwave, over the range | GE JVM3160RFSS | unchanged (matches) | 29-7/8 W x 16-1/8 to 16-1/2 H x 15-1/4 to 15-9/16 D | [GE](https://products.geappliances.com/appliance/gea-compare/%26sku%3DJVM3160RFSS%26sku%3DJVM3150SFSS) |
| Under-counter laundry, 441 (24 in.) | LG WM1455HWA washer + Samsung DV25B6800HW ventless heat-pump dryer, 240 V (owner, 20 Dec 2026; `equipment.UW_DRYER_441`) | as tall as the counter (34.3 in.) | 24 W x 33-1/2 H; washer 22-1/4 deep; dryer 23.6 W x 25.8 D x 33.5 H (still drawn at the earlier 26-3/8 in. box: within 5/8 in.) | [LG WM1455HWA builder spec](https://www.lg.com/us/business/download/resources/CT00021979/WM1455HWA_LG_Pro_Builder_Spec_Sheet_093025[20251008_052549].pdf); dryer: confirm on Samsung's spec sheet |
| Under-counter laundry, 390 middle and upper flats (27 in., 40.8 in. counter) | LG WM3400CW + DLE3400W side by side | as tall as the counter | washer 39 H x 30-1/4 D, dryer 38-11/16 H x 30 D | as W/D-A |
| Bathtub, 60 x 30 alcove | American Standard Princeton 2391.202 | 19.4 in. high | 14 in. high, basin about 12 in. deep; spout about 5 in. over the rim | [Ferguson](https://www.ferguson.com/product/american-standard-princeton-60-x-30-in-soaker-alcove-bathtub-with-right-drain-in-white-a2391202020/_/R-107337) |
| Toilet, elongated two-piece | Kohler Highline K-3999 | 27.4 front to back | 29-3/4 front to back, 18 W, tank top 31-1/4; at least 24 in. stays clear in front of every toilet (code: 21) | [Kohler K-3999 spec](https://resources.kohler.com/webassets/kpna/catalog/pdf/en/K-3999_spec_US-CA_Kohler_en.pdf) |
| Bath vanity | Glacier Bay 30 / 36 in. with top | 33.8 in. high | 34-1/4 in. high | [Home Depot 30 in.](https://www.homedepot.com/p/315985386), [Home Depot 36 in.](https://www.homedepot.com/p/311606052) |
| Kitchen cabinets | Stock base 34-1/2 + 1-1/2 top = 36; wall cabinets 12 deep, bottoms 54 in. up | unchanged (matches) | | [KraftMaid sizes](https://www.kraftmaid.com/kraftmaid/kitchen-cabinet-sizes) |

## Notes
- Furnace size: the M-002 load calc (Manual J method) needs 40k input for all three 390 flats. The upper flat, the largest, loses 20,370 Btu/h at the 9 F design day and about 28,400 Btu/h at -15 F, and a 40k, 96 % furnace puts out 38,400. No 390 furnace needs to be larger. Daikin's 80k modulating size is a 21 in. cabinet, which closet 307 could not take, but it is not needed.
- No 14 in. 96 % furnace sold only as downflow turned up. A 14 in. multipoise unit (Carrier 59TP6 class) installs downflow, which is what F-1 needs.
- The M and P sheets still list the older water heater heights (wh_top 5.0 ft) and the dehumidifier as 12 x 30 x 15 in. with a 6 in. collar. Update them in the next trade-set revision (task 60).
- The range is modelled as a front-control range without a backguard. GE JB645 is used only for its cooktop height, width and depth.
- The furnace sizes for F-A and F-C came from distributor pages, because the dimension table in Daikin's PDF could not be read directly.
