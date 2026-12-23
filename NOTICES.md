# Data and third-party notices

The [MIT License](LICENSE) covers the original application code. It does not relicense third-party code or datasets. Check the source terms before redistributing a refreshed local export. Officeholders and jurisdictions may change between updates.

## Software and presentation

- Three.js r160 and OrbitControls are distributed under the [upstream MIT notice](assets/THREE-LICENSE.txt). The standalone builder packages both locally.
- The U.S. map in `data/states-albers-10m.json` comes from [US Atlas](https://github.com/topojson/us-atlas) by Mike Bostock. See the [ISC notice](licenses/us-atlas.txt).
- The Washington illustration was generated for this application. The 3D figures are schematic. The application icon is an original vector drawing.

## National records

- [Congress Legislators](https://github.com/unitedstates/congress-legislators) supplies congressional membership and committee data under CC0. [The House Clerk](https://clerk.house.gov/) and [the U.S. Senate](https://www.senate.gov/) supply institutional references.
- Executive and judicial records use [the White House](https://www.whitehouse.gov/administration/cabinet/) and [the Supreme Court](https://www.supremecourt.gov/about/biographies.aspx). Governors and the D.C. mayor are checked against [the National Governors Association](https://www.nga.org/governors/) and government sites.
- Selected confirmation votes use [Voteview](https://voteview.com/data) and Senate roll-call records. The dataset preserves links for the individual votes.

## Places and local offices

- Geographic units, boundaries and identifiers are derived from the [U.S. Census Bureau](https://www.census.gov/geographies/reference-files/2025/geo/gazetteer-file.html). Geographic names include normalized and translated [Wikidata](https://www.wikidata.org/wiki/Wikidata:Licensing) labels under CC0. Local additions are keyed to geographic identifiers.
- [WhoGoverns](https://whogoverns.org/data) provides county-level data under CC0. State, territory and local directories supplement those records. [New Hampshire county convention membership](https://gc.nh.gov/rsa/html/II/24/24-mrg.htm) is checked against [Open States](https://github.com/openstates/people/tree/be6c09dfbb2d0d5c5e2c306ed005ac31d1b97161/data/nh/legislature) and the [district seat table](https://gc.nh.gov/rsa/html/lxiii/662/662-5.htm). The dated crosswalk and source links are in `data/nh_conventions.json`.
- Additional public directories include the [Kentucky Department for Local Government](https://kydlgweb.ky.gov/Cities/16_CityHome.cfm), [DC Council](https://dccouncil.gov/councilmembers/), county directories and municipal government pages. Nebraska treasury records preserve the [state's February directory](https://revenue.nebraska.gov/sites/default/files/doc/pad/delinquent_real_prop/2026/web_cntytreasurers_phonelist_2026.pdf) date. The [Arthur County directory](https://arthurcounty.nebraska.gov/node/13) and [state DMV](https://dmv.nebraska.gov/locations/arthur-county) take precedence there because the state revenue list gives a different first name. The public site distinguishes council seats from municipal staff. Shared office or jurisdiction links do not establish personal ties.
- The municipal council seed uses a filtered, normalized subset of [CivicPatch open-data](https://github.com/CivicPatch/open-data/tree/a13ede51a10ab86340e12235b244a8d2e16a7fa0) under [the license at the imported revision](licenses/CivicPatch-CC0.txt). Specific office records also draw on the [New York City Council](https://council.nyc.gov/districts/), [Chicago City Council](https://www.chicago.gov/city/en/about/wards.html), [Los Angeles City Clerk](https://clerk.lacity.gov/articles/current-elected-officials), and public municipal and territorial directories. Each imported office record retains its source URL.
- [MyTown](https://mytown.theboringparts.com/) by The Boring Parts, published as [mytown-local-gov-meetings](https://huggingface.co/datasets/jazzypajamas/mytown-local-gov-meetings), is used under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Records were filtered to selected governing bodies, normalized, matched to geographic codes and grouped by meeting. A mention cannot establish current tenure, attendance or how someone voted.
- Optional updates consult state directories and [Municipal Directory](https://www.municipaldirectory.org/positions/). The downloaded aggregate is excluded from the distributed seed. Respect each source's access conditions and publication terms.

The local interface identifies sources, retrieval dates and, where available, source or term dates. Matching, translations and relationship classifications are application-generated interpretations.
