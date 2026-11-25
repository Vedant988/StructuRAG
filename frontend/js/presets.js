/**
 * Indra OCR Studio — High-Fidelity Archival Presets
 */

export const PRESETS = {
  'marathi-manuscript': {
    name: '1842_pune_land_settlement.png',
    width: 760,
    height: 1020,
    generateScanSvg() {
      return `<svg xmlns="http://www.w3.org/2000/svg" width="760" height="1020" viewBox="0 0 760 1020">
        <rect width="760" height="1020" fill="#F4EFE6" />
        <filter id="grain"><feTurbulence type="fractalNoise" baseFrequency="0.04" numOctaves="3" result="noise"/><feColorMatrix type="matrix" values="0 0 0 0 0.8  0 0 0 0 0.76  0 0 0 0 0.7  0 0 0 0.18 0"/></filter>
        <rect width="760" height="1020" filter="url(#grain)" opacity="0.6"/>
        <circle cx="640" cy="120" r="42" fill="none" stroke="#9E3B20" stroke-width="2.5" stroke-dasharray="4 2"/>
        <circle cx="640" cy="120" r="34" fill="none" stroke="#9E3B20" stroke-width="1"/>
        <text x="640" y="124" font-family="serif" font-size="11" fill="#9E3B20" text-anchor="middle" letter-spacing="1">SURVEY · 1842</text>
        <text x="60" y="90" font-family="'Instrument Serif', serif" font-size="28" fill="#1C1A17">पुणे महसूल दप्तर — जमीन महसूल नोंदणी १८४२</text>
        <line x1="60" y1="105" x2="550" y2="105" stroke="#7A7469" stroke-width="1.2"/>
        <text x="60" y="160" font-family="'Noto Sans Devanagari', serif" font-size="16" fill="#292622">श्री मंत राजमान्य राजश्री बाळासाहेब पेशवे यांचे कारकीर्दीतील महसूल बंदोबस्त.</text>
        <text x="60" y="200" font-family="'Noto Sans Devanagari', serif" font-size="15" fill="#292622">मौजे शिवापूर, परगणे हवेली येथील शेतजमीन मोजणी व खंडणीचा तपशील खालीलप्रमाणे असे:</text>
        <text x="60" y="240" font-family="'Noto Sans Devanagari', serif" font-size="15" fill="#292622">१. विठोबा तात्या पाटील — जमीन बिघे ३२, काळी कसदार, वार्षिक खंड रु. ४५/- रोख.</text>
        <text x="60" y="280" font-family="'Noto Sans Devanagari', serif" font-size="15" fill="#292622">२. सखाराम बापू शेठ — जमीन बिघे १८, तांबडी मध्यम, विहीर बागायत, खंड रु. २८/-.</text>
        <text x="60" y="320" font-family="'Noto Sans Devanagari', serif" font-size="15" fill="#292622">३. खंडूजी नाईक सरंजाम — इनाम जमीन बिघे ४०, सदर जमिनीस सारा माफ असे.</text>
        <text x="60" y="370" font-family="'Noto Sans Devanagari', serif" font-size="16" fill="#292622">सदर नोंदी प्रमाणे यंदाचा खरीप व रब्बी वसुली अंमलदार यांनी थेट तिजोरीत जमा करावा.</text>
        <text x="60" y="410" font-family="'Noto Sans Devanagari', serif" font-size="15" fill="#292622">याजविषयी कोणतीही हयगय अथवा तक्रार चालणार नाही. स्वाक्षरी कारकून महसूल विभाग.</text>
        <rect x="60" y="460" width="640" height="1" fill="#C5BEB1"/>
        <text x="60" y="500" font-family="'Instrument Serif', serif" font-size="20" fill="#1C1A17">English Collectorate Endorsement:</text>
        <text x="60" y="535" font-family="'Geist', sans-serif" font-size="14" fill="#3D3A35">Examined and verified against the revenue roll of Talooka Haveli.</text>
        <text x="60" y="565" font-family="'Geist', sans-serif" font-size="14" fill="#3D3A35">Total assessed demand: Rs. 1,480 Company Silver. Certified correct.</text>
        <text x="460" y="660" font-family="'Instrument Serif', serif" font-style="italic" font-size="18" fill="#2A2825">H. E. Goldsmid, C.S.</text>
        <text x="460" y="685" font-family="'Geist', sans-serif" font-size="11" fill="#6E6A63">Superintendent of Revenue Survey</text>
      </svg>`;
    },
    timings: { total_ms: 214.2, det_ms: 72.0, rec_ms: 142.2 },
    blocks: [
      { id: 'm0', type: 'heading', text: 'पुणे महसूल दप्तर — जमीन महसूल नोंदणी १८४२', bbox: { x: 52, y: 64, width: 512, height: 42 }, conf: 0.994 },
      { id: 'm1', type: 'line', text: 'श्री मंत राजमान्य राजश्री बाळासाहेब पेशवे यांचे कारकीर्दीतील महसूल बंदोबस्त.', bbox: { x: 52, y: 140, width: 620, height: 28 }, conf: 0.988 },
      { id: 'm2', type: 'line', text: 'मौजे शिवापूर, परगणे हवेली येथील शेतजमीन मोजणी व खंडणीचा तपशील खालीलप्रमाणे असे:', bbox: { x: 52, y: 180, width: 640, height: 28 }, conf: 0.991 },
      { id: 'm3', type: 'line', text: '१. विठोबा तात्या पाटील — जमीन बिघे ३२, काळी कसदार, वार्षिक खंड रु. ४५/- रोख.', bbox: { x: 52, y: 220, width: 630, height: 28 }, conf: 0.985 },
      { id: 'm4', type: 'line', text: '२. सखाराम बापू शेठ — जमीन बिघे १८, तांबडी मध्यम, विहीर बागायत, खंड रु. २८/-.', bbox: { x: 52, y: 260, width: 620, height: 28 }, conf: 0.982 },
      { id: 'm5', type: 'line', text: '३. खंडूजी नाईक सरंजाम — इनाम जमीन बिघे ४०, सदर जमिनीस सारा माफ असे.', bbox: { x: 52, y: 300, width: 605, height: 28 }, conf: 0.989 },
      { id: 'm6', type: 'line', text: 'सदर नोंदी प्रमाणे यंदाचा खरीप व रब्बी वसुली अंमलदार यांनी थेट तिजोरीत जमा करावा.', bbox: { x: 52, y: 350, width: 640, height: 28 }, conf: 0.884 },
      { id: 'm7', type: 'line', text: 'याजविषयी कोणतीही हयगय अथवा तक्रार चालणार नाही. स्वाक्षरी कारकून महसूल विभाग.', bbox: { x: 52, y: 390, width: 630, height: 28 }, conf: 0.984 },
      { id: 'm8', type: 'heading', text: 'English Collectorate Endorsement:', bbox: { x: 52, y: 478, width: 340, height: 32 }, conf: 0.996 },
      { id: 'm9', type: 'line', text: 'Examined and verified against the revenue roll of Talooka Haveli.', bbox: { x: 52, y: 518, width: 520, height: 24 }, conf: 0.993 },
      { id: 'm10', type: 'line', text: 'Total assessed demand: Rs. 1,480 Company Silver. Certified correct.', bbox: { x: 52, y: 548, width: 535, height: 24 }, conf: 0.991 },
      { id: 'm11', type: 'line', text: 'H. E. Goldsmid, C.S.', bbox: { x: 452, y: 638, width: 195, height: 28 }, conf: 0.989 },
      { id: 'm12', type: 'line', text: 'Superintendent of Revenue Survey', bbox: { x: 452, y: 670, width: 235, height: 22 }, conf: 0.994 },
    ],
    markdown: `## पुणे महसूल दप्तर — जमीन महसूल नोंदणी १८४२

श्री मंत राजमान्य राजश्री बाळासाहेब पेशवे यांचे कारकीर्दीतील महसूल बंदोबस्त.

मौजे शिवापूर, परगणे हवेली येथील शेतजमीन मोजणी व खंडणीचा तपशील खालीलप्रमाणे असे:
- **१. विठोबा तात्या पाटील** — जमीन बिघे ३२, काळी कसदार, वार्षिक खंड रु. ४५/- रोख.
- **२. सखाराम बापू शेठ** — जमीन बिघे १८, तांबडी मध्यम, विहीर बागायत, खंड रु. २८/-.
- **३. खंडूजी नाईक सरंजाम** — इनाम जमीन बिघे ४०, सदर जमिनीस सारा माफ असे.

सदर नोंदी प्रमाणे यंदाचा खरीप व रब्बी वसुली अंमलदार यांनी थेट तिजोरीत जमा करावा. याजविषयी कोणतीही हयगय अथवा तक्रार चालणार नाही. स्वाक्षरी कारकून महसूल विभाग.

---

### English Collectorate Endorsement:
Examined and verified against the revenue roll of Talooka Haveli. Total assessed demand: Rs. 1,480 Company Silver. Certified correct.

*H. E. Goldsmid, C.S.*  
Superintendent of Revenue Survey`,
  },

  'government-gazette': {
    name: 'central_provinces_gazette.png',
    width: 760,
    height: 960,
    generateScanSvg() {
      return `<svg xmlns="http://www.w3.org/2000/svg" width="760" height="960" viewBox="0 0 760 960">
        <rect width="760" height="960" fill="#F8F6F2" />
        <line x1="380" y1="120" x2="380" y2="860" stroke="#DDD7CC" stroke-width="1" stroke-dasharray="2 2"/>
        <text x="380" y="65" font-family="'Instrument Serif', serif" font-size="32" fill="#151413" text-anchor="middle">THE CENTRAL PROVINCES GAZETTE</text>
        <text x="380" y="90" font-family="'IBM Plex Mono', monospace" font-size="11" fill="#757067" text-anchor="middle">PUBLISHED BY AUTHORITY · NAGPUR, FRIDAY, OCTOBER 14</text>
        <line x1="40" y1="105" x2="720" y2="105" stroke="#151413" stroke-width="1.8"/>
        <text x="45" y="145" font-family="'Instrument Serif', serif" font-size="18" fill="#151413">PART I — NOTIFICATIONS</text>
        <text x="45" y="175" font-family="'Geist', sans-serif" font-size="13" fill="#2E2C28">No. 408-A — In exercise of the powers</text>
        <text x="45" y="195" font-family="'Geist', sans-serif" font-size="13" fill="#2E2C28">conferred by section 27 of the Land</text>
        <text x="45" y="215" font-family="'Geist', sans-serif" font-size="13" fill="#2E2C28">Revenue Act, the Governor in Council</text>
        <text x="45" y="235" font-family="'Geist', sans-serif" font-size="13" fill="#2E2C28">is pleased to appoint the Assistant</text>
        <text x="45" y="255" font-family="'Geist', sans-serif" font-size="13" fill="#2E2C28">Commissioner of Wardha to conduct the</text>
        <text x="45" y="275" font-family="'Geist', sans-serif" font-size="13" fill="#2E2C28">revised assessment in Arvi Tehsil.</text>
        <text x="405" y="145" font-family="'Instrument Serif', serif" font-size="18" fill="#151413">PUBLIC WORKS DEPARTMENT</text>
        <text x="405" y="175" font-family="'Geist', sans-serif" font-size="13" fill="#2E2C28">Tenders are invited for the construction</text>
        <text x="405" y="195" font-family="'Geist', sans-serif" font-size="13" fill="#2E2C28">of masonry culvert on Great Eastern Road.</text>
        <text x="405" y="215" font-family="'Geist', sans-serif" font-size="13" fill="#2E2C28">Estimated cost: Rs. 14,200.</text>
        <text x="405" y="235" font-family="'Geist', sans-serif" font-size="13" fill="#2E2C28">Earnest money: Rs. 300 to be deposited.</text>
      </svg>`;
    },
    timings: { total_ms: 198.5, det_ms: 68.2, rec_ms: 130.3 },
    blocks: [
      { id: 'g0', type: 'heading', text: 'THE CENTRAL PROVINCES GAZETTE', bbox: { x: 120, y: 34, width: 520, height: 42 }, conf: 0.998 },
      { id: 'g1', type: 'line', text: 'PUBLISHED BY AUTHORITY · NAGPUR, FRIDAY, OCTOBER 14', bbox: { x: 160, y: 76, width: 440, height: 20 }, conf: 0.992 },
      { id: 'g2', type: 'heading', text: 'PART I — NOTIFICATIONS', bbox: { x: 40, y: 126, width: 250, height: 26 }, conf: 0.995 },
      { id: 'g3', type: 'line', text: 'No. 408-A — In exercise of the powers conferred by section 27 of the Land Revenue Act, the Governor in Council is pleased to appoint the Assistant Commissioner of Wardha to conduct the revised assessment in Arvi Tehsil.', bbox: { x: 40, y: 158, width: 325, height: 130 }, conf: 0.875 },
      { id: 'g4', type: 'heading', text: 'PUBLIC WORKS DEPARTMENT', bbox: { x: 400, y: 126, width: 285, height: 26 }, conf: 0.996 },
      { id: 'g5', type: 'line', text: 'Tenders are invited for the construction of masonry culvert on Great Eastern Road. Estimated cost: Rs. 14,200. Earnest money: Rs. 300 to be deposited.', bbox: { x: 400, y: 158, width: 330, height: 90 }, conf: 0.991 },
    ],
    markdown: `# THE CENTRAL PROVINCES GAZETTE
*PUBLISHED BY AUTHORITY · NAGPUR, FRIDAY, OCTOBER 14*

---

### PART I — NOTIFICATIONS
No. 408-A — In exercise of the powers conferred by section 27 of the Land Revenue Act, the Governor in Council is pleased to appoint the Assistant Commissioner of Wardha to conduct the revised assessment in Arvi Tehsil.

### PUBLIC WORKS DEPARTMENT
Tenders are invited for the construction of masonry culvert on Great Eastern Road. Estimated cost: Rs. 14,200. Earnest money: Rs. 300 to be deposited.`,
  },

  'specimen-table': {
    name: 'herbarium_specimen_ledger_table.png',
    width: 760,
    height: 940,
    generateScanSvg() {
      return `<svg xmlns="http://www.w3.org/2000/svg" width="760" height="940" viewBox="0 0 760 940">
        <rect width="760" height="940" fill="#F5F1E8" />
        <rect x="40" y="40" width="680" height="860" fill="none" stroke="#D1CABE" stroke-width="1.2"/>
        <text x="55" y="80" font-family="'Instrument Serif', serif" font-size="24" fill="#24211D">HERBARIUM SPECIMEN LEDGER · WESTERN GHATS SURVEY (1896)</text>
        <rect x="40" y="110" width="680" height="34" fill="#ECE6D9" />
        <line x1="40" y1="110" x2="720" y2="110" stroke="#7A7469" stroke-width="1.5"/>
        <line x1="40" y1="144" x2="720" y2="144" stroke="#7A7469" stroke-width="1.5"/>
        <line x1="170" y1="110" x2="170" y2="385" stroke="#D1CABE" stroke-width="1"/>
        <line x1="390" y1="110" x2="390" y2="385" stroke="#D1CABE" stroke-width="1"/>
        <line x1="560" y1="110" x2="560" y2="385" stroke="#D1CABE" stroke-width="1"/>
        <text x="55" y="132" font-family="'IBM Plex Mono', monospace" font-size="11" fill="#4A453E" font-weight="600">CAT NO.</text>
        <text x="185" y="132" font-family="'IBM Plex Mono', monospace" font-size="11" fill="#4A453E" font-weight="600">BOTANICAL SPECIMEN</text>
        <text x="405" y="132" font-family="'IBM Plex Mono', monospace" font-size="11" fill="#4A453E" font-weight="600">LOCALITY &amp; ELEVATION</text>
        <text x="575" y="132" font-family="'IBM Plex Mono', monospace" font-size="11" fill="#4A453E" font-weight="600">COLLECTOR</text>
        <text x="55" y="180" font-family="'IBM Plex Mono', monospace" font-size="13" fill="#24211D">#WG-104</text>
        <text x="185" y="180" font-family="'Geist', sans-serif" font-size="14" fill="#24211D">Cinnamomum malabatrum</text>
        <text x="405" y="180" font-family="'Geist', sans-serif" font-size="13" fill="#4A453E">Mahabaleshwar (1,340 m)</text>
        <text x="575" y="180" font-family="'Geist', sans-serif" font-size="13" fill="#4A453E">Dr. T. Cooke</text>
        <line x1="40" y1="205" x2="720" y2="205" stroke="#E2DCD1" stroke-width="1"/>
        <text x="55" y="240" font-family="'IBM Plex Mono', monospace" font-size="13" fill="#24211D">#WG-105</text>
        <text x="185" y="240" font-family="'Geist', sans-serif" font-size="14" fill="#24211D">Strobilanthes callosus</text>
        <text x="405" y="240" font-family="'Geist', sans-serif" font-size="13" fill="#4A453E">Khandala Ghats (620 m)</text>
        <text x="575" y="240" font-family="'Geist', sans-serif" font-size="13" fill="#4A453E">G. M. Woodrow</text>
        <line x1="40" y1="265" x2="720" y2="265" stroke="#E2DCD1" stroke-width="1"/>
        <text x="55" y="300" font-family="'IBM Plex Mono', monospace" font-size="13" fill="#24211D">#WG-106</text>
        <text x="185" y="300" font-family="'Geist', sans-serif" font-size="14" fill="#24211D">Memecylon umbellatum</text>
        <text x="405" y="300" font-family="'Geist', sans-serif" font-size="13" fill="#4A453E">Matheran Ridge (780 m)</text>
        <text x="575" y="300" font-family="'Geist', sans-serif" font-size="13" fill="#4A453E">Dr. T. Cooke</text>
        <line x1="40" y1="325" x2="720" y2="325" stroke="#E2DCD1" stroke-width="1"/>
        <text x="55" y="360" font-family="'IBM Plex Mono', monospace" font-size="13" fill="#24211D">#WG-107</text>
        <text x="185" y="360" font-family="'Geist', sans-serif" font-size="14" fill="#24211D">Syzygium cumini (L.)</text>
        <text x="405" y="360" font-family="'Geist', sans-serif" font-size="13" fill="#4A453E">Bhimashankar (950 m)</text>
        <text x="575" y="360" font-family="'Geist', sans-serif" font-size="13" fill="#4A453E">J. S. Gamble</text>
        <line x1="40" y1="385" x2="720" y2="385" stroke="#7A7469" stroke-width="1.5"/>
      </svg>`;
    },
    timings: { total_ms: 184.2, det_ms: 54.0, rec_ms: 130.2 },
    blocks: [
      {
        id: 't0',
        type: 'heading',
        text: 'HERBARIUM SPECIMEN LEDGER · WESTERN GHATS SURVEY (1896)',
        bbox: { x: 50, y: 56, width: 640, height: 32 },
        conf: 0.996,
      },
      {
        id: 't-hdr',
        type: 'table-row',
        label: 'Header Row',
        text: 'CAT NO. | BOTANICAL SPECIMEN | LOCALITY & ELEVATION | COLLECTOR',
        bbox: { x: 40, y: 110, width: 680, height: 34 },
        conf: 0.995,
      },
      {
        id: 't-r1',
        type: 'table-row',
        label: 'Specimen #WG-104',
        text: '#WG-104 · Cinnamomum malabatrum · Mahabaleshwar (1,340 m) · Dr. T. Cooke',
        bbox: { x: 40, y: 144, width: 680, height: 61 },
        conf: 0.993,
      },
      {
        id: 't-r2',
        type: 'table-row',
        label: 'Specimen #WG-105',
        text: '#WG-105 · Strobilanthes callosus · Khandala Ghats (620 m) · G. M. Woodrow',
        bbox: { x: 40, y: 205, width: 680, height: 60 },
        conf: 0.991,
      },
      {
        id: 't-r3',
        type: 'table-row',
        label: 'Specimen #WG-106',
        text: '#WG-106 · Memecylon umbellatum · Matheran Ridge (780 m) · Dr. T. Cooke',
        bbox: { x: 40, y: 265, width: 680, height: 60 },
        conf: 0.989,
      },
      {
        id: 't-r4',
        type: 'table-row',
        label: 'Specimen #WG-107',
        text: '#WG-107 · Syzygium cumini (L.) · Bhimashankar (950 m) · J. S. Gamble',
        bbox: { x: 40, y: 325, width: 680, height: 60 },
        conf: 0.994,
      },
      {
        id: 't-table',
        type: 'table',
        label: 'Table Frame',
        bbox: { x: 40, y: 110, width: 680, height: 275 },
        conf: 0.992,
        html: `<table class="editorial-table">
          <thead>
            <tr data-row-id="t-hdr">
              <th>Cat No.</th>
              <th>Botanical Specimen</th>
              <th>Locality &amp; Elevation</th>
              <th>Collector</th>
            </tr>
          </thead>
          <tbody>
            <tr data-row-id="t-r1">
              <td><strong>#WG-104</strong></td>
              <td><em>Cinnamomum malabatrum</em></td>
              <td>Mahabaleshwar (1,340 m)</td>
              <td>Dr. T. Cooke</td>
            </tr>
            <tr data-row-id="t-r2">
              <td><strong>#WG-105</strong></td>
              <td><em>Strobilanthes callosus</em></td>
              <td>Khandala Ghats (620 m)</td>
              <td>G. M. Woodrow</td>
            </tr>
            <tr data-row-id="t-r3">
              <td><strong>#WG-106</strong></td>
              <td><em>Memecylon umbellatum</em></td>
              <td>Matheran Ridge (780 m)</td>
              <td>Dr. T. Cooke</td>
            </tr>
            <tr data-row-id="t-r4">
              <td><strong>#WG-107</strong></td>
              <td><em>Syzygium cumini (L.)</em></td>
              <td>Bhimashankar (950 m)</td>
              <td>J. S. Gamble</td>
            </tr>
          </tbody>
        </table>`,
      },
    ],
    markdown: `## HERBARIUM SPECIMEN LEDGER · WESTERN GHATS SURVEY (1896)

| Cat No. | Botanical Specimen | Locality & Elevation | Collector |
| :--- | :--- | :--- | :--- |
| **#WG-104** | *Cinnamomum malabatrum* | Mahabaleshwar (1,340 m) | Dr. T. Cooke |
| **#WG-105** | *Strobilanthes callosus* | Khandala Ghats (620 m) | G. M. Woodrow |
| **#WG-106** | *Memecylon umbellatum* | Matheran Ridge (780 m) | Dr. T. Cooke |
| **#WG-107** | *Syzygium cumini (L.)* | Bhimashankar (950 m) | J. S. Gamble |`,
  },
};
