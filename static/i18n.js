(function () {
  const KEY = "mlinktv_lang";
  const DICT = {
    "Račun i Prijedlozi": "Account & Feedback",
    "Pomognite programeru da unaprijedi mLinkTV Panel": "Help the Developer Improve mLinkTV Panel",
    "Panel je besplatan i bez ograničenja. Imate ideju za novu značajku, prijedlog ili ste pronašli grešku? Pošaljite poruku programeru.": "The panel is free and unlimited. Have a feature idea, suggestion, or found a bug? Send a message to the developer.",
    "Npr. Bilo bi super dodati...": "E.g. It would be great to add...",
    "Pošalji prijedlog": "Send Feedback",

    "Računi i Licenca": "Accounts & License",
    "Promjena vlastite lozinke": "Change Your Password",
    "Trenutna lozinka": "Current password",
    "Nova lozinka": "New password",
    "Promijeni lozinku": "Change Password",
    "Zatraži aktivaciju licence (Poruka programeru)": "Request License Activation (Message Developer)",
    "Zatraži aktivaciju licence (Message programeru)": "Request License Activation (Message Developer)",
    "Nemate ključ? Pošaljite poruku programeru — vaš Machine ID i hostname šalju se automatski.": "Don't have a key? Send a message to the developer — your Machine ID and hostname are sent automatically.",
    "Vaš kontakt (Email, Telegram, WhatsApp...)": "Your contact (Email, Telegram, WhatsApp...)",
    "Npr. Trebao bih licencu na 1 godinu...": "E.g. I would need a 1-year license...",
    "Pošalji zahtjev programeru": "Send Request to Developer",
    "Aktivacija licence": "License Activation",
    "Preostalo dana:": "Days remaining:",
    "Aktiviraj softver": "Activate Software",
    "Activate softver": "Activate Software",

    "Vrijeme": "Time",
    "Klijent / IP": "Client / IP",
    "Machine ID (puni)": "Machine ID (full)",
    "Trenutna licenca": "Current License",
    "Kontakt": "Contact",
    "Poruka": "Message",

    "Poruke i zahtjevi klijenata": "Client Messages & Requests",
    "Ukupno:": "Total:",
    "VRIJEME": "TIME",
    "KLIJENT / IP": "CLIENT / IP",
    "MACHINE ID (PUNI)": "MACHINE ID (FULL)",
    "TRENUTNA LICENCA": "CURRENT LICENSE",
    "KONTAKT": "CONTACT",
    "PORUKA": "MESSAGE",
    "Pročitano": "Read",
    "Vrijedi do:": "Valid until:",
    "Kor:": "Users:",

    "Online korisnici (zadnjih 5 min)": "Online Users (last 5 min)",
    "Natrag na Admin Panel": "Back to Admin Panel",
    "MAC ADRESA": "MAC ADDRESS",
    "ZADNJI PUT VIĐEN": "LAST SEEN",
    "Trenutno nema aktivnih korisnika u zadnjih 5 minuta.": "No active users in the last 5 minutes.",

    "Povlači najnoviju verziju koda. Baza podataka i korisnici ostaju netaknuti.": "Pulls the latest version of the code. Database and users remain untouched.",
    "Panel je ažuran (verzija:": "Panel is up to date (version:",
    "Provjeri update": "Check for Updates",

    "Postavke (EPG & TMDB)": "Settings (EPG & TMDB)",
    "EPG Link 1 (primarni)": "EPG Link 1 (primary)",
    "EPG Link 2 (sekundarni)": "EPG Link 2 (secondary)",
    "Sigurnosna kopija baze (Backup & Restore)": "Database Backup & Restore",
    "Preuzmite kompletnu trenutnu bazu podataka (": "Download the complete current database (",
    ") na računalo:": ") to your computer:",
    "Preuzmi backup baze (.db)": "Download database backup (.db)",
    "Učitajte spremljenu ": "Upload a saved ",
    " datoteku i nastavite raditi:": " file and continue working:",
    "Vrati backup (.db)": "Restore backup (.db)",
    "EPG Link 2 (npr. RS / SR)": "EPG Link 2 (e.g. RS / SR)",
    "EPG Link 3 (npr. BA / SI / ostalo)": "EPG Link 3 (e.g. BA / SI / other)",
    "Spremi EPG linkove": "Save EPG Links",
    "Grupe / Kategorije": "Groups / Categories",
    "Nova kategorija (npr.": "New category (e.g.",
    "Dodaj kategoriju": "Add Category",
    "Naziv kategorije": "Category Name",
    "Title kategorije": "Category Name",

    "Naziv radio postaje": "Radio station title",
    "Title radio postaje": "Radio station title",
    "Radio kanali": "Radio Channels",
    "Dodaj radio": "Add Radio",
    "Pretraži u tablici (ime, MAC, IP, kategor": "Search table (name, MAC, IP, category",

    "Korisnik": "User",
    "Ističe": "Expires",
    "Zadnji IP": "Last IP",
    "AKTIVAN": "ACTIVE",
    "ISTEKAO": "EXPIRED",
    "NEAKTIVAN": "INACTIVE",
    "Dozvoljene grupe:": "Allowed groups:",
    "Sve": "All",
    "Ništa": "None",
    "Dodaj korisnika": "Add User",
    "(prazno za STB)": "(empty for STB)",
    "MAC (npr.": "MAC (e.g.",
    "Pretraži u tablici (ime, MAC, IP, kategor": "Search table (name, MAC, IP, category",
    "Radio kanali": "Radio Channels",
    "Dodaj radio": "Add Radio",
    "Title radio postaje": "Radio station title",

    "Korisnici": "Users",
    "TV Kanali": "TV Channels",
    "TV Kanali (Live TV)": "TV Channels (Live TV)",
    "Videoteka": "Movies (VOD)",
    "Radio": "Radio",
    "Postavke (EPG / TMDB)": "Settings (EPG / TMDB)",
    "Nadogradnja sustava": "System Update",
    "Komunikacija klijenata": "Client Messages",
    "Račun / Licenca": "Account / License",
    "Instalacije (Licence)": "Installations (Licenses)",
    "Odjava": "Logout",
    "Natrag na Panel": "Back to Panel",
    "Dodaj kanal": "Add Channel",
    "Dodaj film": "Add Movie",
    "Povuci s TMDB": "Fetch from TMDB",
    "Uredi": "Edit",
    "Obriši": "Delete",
    "Prebaci izvor": "Switch Source",
    "Spremi promjene": "Save Changes",
    "Odustani": "Cancel",
    "Odaberi logo": "Choose Logo",
    "Spremi TMDB ključ": "Save TMDB Key",
    "Povuci kanale": "Pull Channels",
    "Pregled": "View",
    "Aktiviraj": "Activate",
    "Prijavi se": "Sign In",
    "Preuzmi .m3u": "Download .m3u",
    "Br.": "No.",
    "Ime": "Name",
    "Grupa": "Group",
    "Aktivni izvor": "Active Source",
    "Akcije": "Actions",
    "GLAVNI": "PRIMARY",
    "Naziv": "Title",
    "Kategorija": "Category",
    "Uzrast": "Rating",
    "Broj kanala": "Channel Number",
    "Ime kanala": "Channel Name",
    "Glavni izvor (URL)": "Primary Source (URL)",
    "Backup izvor (URL)": "Backup Source (URL)",
    "Uredi kanal": "Edit Channel",
    "Uredi film": "Edit Movie",
    "Korisničko ime": "Username",
    "Lozinka": "Password",
    "Naziv filma": "Movie Title",
    "Opis filma": "Movie Overview",
    "Ključ licence": "License Key",
    "Traži logo...": "Search logo...",
    "TMDB API ključ (v3 auth)": "TMDB API key (v3 auth)",
    "Aktivne instalacije": "Active Installations",
    "ukupno": "total",
    "LICENCA": "LICENSE",
    "VRIJEDI DO": "EXPIRES",
    "ZADNJI PING": "LAST PING",
    "DALJINSKA AKTIVACIJA": "REMOTE ACTIVATION",
    "IP ADRESA": "IP ADDRESS",
    "Licenca aktivna do:": "License active until:",
    "Sva prava pridržana": "All rights reserved"
  };
  function translateText(lang) {
    if (lang !== "en") return;
    const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, null);
    let n;
    while ((n = w.nextNode())) {
      const p = n.parentNode;
      if (!p || ["SCRIPT","STYLE","CODE","TEXTAREA"].includes(p.tagName)) continue;
      let v = n.nodeValue;
      for (const [hr, en] of Object.entries(DICT)) {
        if (v.includes(hr)) v = v.split(hr).join(en);
      }
      if (v !== n.nodeValue) n.nodeValue = v;
    }
    document.querySelectorAll("input[placeholder],textarea[placeholder]").forEach(el => {
      let ph = el.getAttribute("placeholder");
      for (const [hr, en] of Object.entries(DICT)) {
        if (ph.includes(hr)) el.setAttribute("placeholder", ph.split(hr).join(en));
      }
    });
  }
  
  function injectLangStyle() {
    if (document.getElementById("mlinktv-lang-style")) return;
    const s = document.createElement("style");
    s.id = "mlinktv-lang-style";
    s.textContent = `
      #mlinktv-lang-switch {
        display: inline-flex !important;
        align-items: center !important;
        gap: 6px !important;
        padding: 4px !important;
        margin-left: 14px !important;
        background: rgba(255, 255, 255, 0.12) !important;
        backdrop-filter: blur(10px) !important;
        -webkit-backdrop-filter: blur(10px) !important;
        border: 1px solid rgba(255, 255, 255, 0.25) !important;
        border-radius: 999px !important;
        box-shadow: 0 4px 14px rgba(0, 0, 0, 0.22), inset 0 1px 0 rgba(255, 255, 255, 0.25) !important;
      }
      #mlinktv-lang-switch button {
        display: inline-flex !important;
        align-items: center !important;
        border-radius: 999px !important;
        padding: 5px 12px !important;
        margin: 0 !important;
        border: 1px solid rgba(255, 255, 255, 0.18) !important;
        transition: all 0.2s ease !important;
        font-weight: 700 !important;
        font-size: 12px !important;
        line-height: 1.2 !important;
        cursor: pointer !important;
      }
      #mlinktv-lang-switch button:hover {
        filter: brightness(1.12);
        transform: translateY(-1px);
      }
    `;
    document.head.appendChild(s);
  }

  
  function setupHiddenLicenses() {
    let targetUrl = "/admin/installations";
    document.querySelectorAll("a, button").forEach(el => {
      const txt = (el.textContent || "").trim();
      if (txt.includes("Instalacije (Licence)") || txt.includes("Installations (Licenses)")) {
        if (el.tagName === "A" && el.getAttribute("href")) {
          targetUrl = el.getAttribute("href");
        }
        el.style.display = "none";
      }
    });

    const h1 = document.querySelector("h1");
    if (h1 && !h1.dataset.secretBound) {
      h1.dataset.secretBound = "1";
      const logo = h1.querySelector("span") || h1;
      logo.style.cursor = "pointer";
      logo.title = "mLinkTV";
      logo.addEventListener("dblclick", (e) => {
        e.preventDefault();
        window.location.href = targetUrl;
      });
    }
  }

  
  function replaceUnlimitedText() {
    document.querySelectorAll("div, p, span, small").forEach(el => {
      if (el.children.length === 0 && (el.textContent || "").trim() === "UNLIMITED licenca aktivna") {
        el.textContent = "Created by Mir0M";
      }
    });
  }

  
  function renameAccountButton() {
    document.querySelectorAll("a, button").forEach(el => {
      const txt = (el.textContent || "").trim();
      if (txt.includes("Račun / Licenca") || txt.includes("Account / License")) {
        const isEn = (localStorage.getItem("mlinktv_lang") || "hr") === "en";
        el.innerHTML = el.innerHTML
          .replace("Račun / Licenca", isEn ? "Account" : "Račun")
          .replace("Account / License", isEn ? "Account" : "Račun");
      }
    });
  }

  function injectToggle() {
    renameAccountButton();
    replaceUnlimitedText();
    setupHiddenLicenses();
    injectLangStyle();
    if (document.getElementById("mlinktv-lang-switch")) return;
    const lang = localStorage.getItem(KEY) || "hr";
    const box = document.createElement("div");
    box.id = "mlinktv-lang-switch";
    box.style.cssText = "display:inline-flex;align-items:center;gap:2px;padding:3px;background:rgba(255,255,255,0.12);backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);border:1px solid rgba(255,255,255,0.28);border-radius:999px;box-shadow:0 4px 14px rgba(0,0,0,0.22),inset 0 1px 0 rgba(255,255,255,0.25);margin-left:12px;font-size:12px;font-weight:700;vertical-align:middle;";
    [["hr","🇭🇷 HR"],["en","🇬🇧 EN"]].forEach(([code, lbl]) => {
      const b = document.createElement("button");
      b.type = "button"; b.innerHTML = (code === "hr" ? '<svg width="16" height="11" viewBox="0 0 3 2" style="vertical-align:middle;border-radius:2px;margin-right:5px;"><rect width="3" height="2" fill="#fff"/><rect width="3" height="0.67" y="0" fill="#ff0000"/><rect width="3" height="0.67" y="1.33" fill="#171796"/><rect x="1.2" y="0.6" width="0.6" height="0.8" fill="#ff0000" rx="0.1"/></svg>HR' : '<svg width="16" height="11" viewBox="0 0 60 30" style="vertical-align:middle;border-radius:2px;margin-right:5px;"><rect width="60" height="30" fill="#012169"/><path d="M0,0 L60,30 M60,0 L0,30" stroke="#fff" stroke-width="6"/><path d="M0,0 L60,30 M60,0 L0,30" stroke="#C8102E" stroke-width="2"/><path d="M30,0 v30 M0,15 h60" stroke="#fff" stroke-width="10"/><path d="M30,0 v30 M0,15 h60" stroke="#C8102E" stroke-width="6"/></svg>EN');
      const a = lang === code;
      b.style.cssText = "display:inline-flex;align-items:center;border:none;border-radius:999px;cursor:pointer;padding:5px 11px;transition:all .2s ease;background:" + (a ? "linear-gradient(135deg,rgba(250,204,21,0.95),rgba(234,179,8,0.88))" : "transparent") + ";color:" + (a ? "#0f172a" : "#fff") + ";box-shadow:" + (a ? "0 2px 8px rgba(250,204,21,0.35),inset 0 1px 0 rgba(255,255,255,0.5)" : "none") + ";";
      b.onclick = () => { if (localStorage.getItem(KEY) !== code) { localStorage.setItem(KEY, code); location.reload(); } };
      box.appendChild(b);
    });
    const h1 = document.querySelector("h1");
    const tb = document.querySelector(".topbar");
    if (h1 && h1.textContent.includes("mLinkTV")) h1.appendChild(box);
    else if (tb) { tb.firstElementChild.style.display = "inline-flex"; tb.firstElementChild.appendChild(box); }
    else { box.style.cssText += "position:fixed;top:12px;right:12px;z-index:99999;background:#252c61;"; document.body.appendChild(box); }
  }
  document.addEventListener("DOMContentLoaded", () => {
    injectToggle();
    translateText(localStorage.getItem(KEY) || "hr");
  });
})();

// --- Plex DVR translations ---
(function(){
  const plexDict = {
    "Plex DVR / HDHomeRun integracija": "Plex DVR / HDHomeRun Integration",
    "Upiši donje adrese u Plex Media Server (": "Enter the addresses below in Plex Media Server (",
    ") kako bi učitao TV kanale i EPG vodič.": ") to load TV channels and the EPG guide.",
    "Postavke": "Settings",
    "DVR Tuner adresa (Enter address manually)": "DVR Tuner Address (Enter address manually)",
    "XMLTV EPG adresa (Have an XMLTV guide on your server?)": "XMLTV EPG Address (Have an XMLTV guide on your server?)",
    "Kopiraj": "Copy",
    "Kopirano!": "Copied!",
    "Brza provjera ruta": "Quick route check",
    "Upute za spajanje u Plexu:": "How to connect in Plex:",
    "Otvori Plex Web": "Open Plex Web",
    "Klikni": "Click",
    "i zalijepi": "and paste the",
    "DVR Tuner adresu": "DVR Tuner address",
    "Na koraku za TV vodič klikni": "On the TV guide step, click",
    "XMLTV EPG adresu": "XMLTV EPG address",
    "Uskladi kanale i klikni": "Match channels and click"
  };

  function translatePlexTab() {
    const tab = document.getElementById("tab-plex");
    if (!tab) return;
    const isEn = (localStorage.getItem("lang") || localStorage.getItem("mlinktv_lang") || document.documentElement.lang || "hr").toLowerCase().startsWith("en");
    if (!isEn) return;

    const walker = document.createTreeWalker(tab, NodeFilter.SHOW_TEXT, null, false);
    let node;
    while ((node = walker.nextNode())) {
      let val = node.nodeValue;
      for (const [hr, en] of Object.entries(plexDict)) {
        if (val.includes(hr)) {
          val = val.split(hr).join(en);
        }
      }
      if (val !== node.nodeValue) node.nodeValue = val;
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    translatePlexTab();
    setTimeout(translatePlexTab, 150);
  });
})();

// --- Auto-logout translations ---
(function(){
  const dict = {
    "Automatska odjava nakon neaktivnosti (minute)": "Auto-logout after inactivity (minutes)",
    "0 = isključeno. Zadano: 10 minuta.": "0 = disabled. Default: 10 minutes."
  };
  function translateAutoLogout() {
    const isEn = (localStorage.getItem("lang") || localStorage.getItem("mlinktv_lang") || document.documentElement.lang || "hr").toLowerCase().startsWith("en");
    if (!isEn) return;
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, null, false);
    let node;
    while ((node = walker.nextNode())) {
      let val = node.nodeValue;
      for (const [hr, en] of Object.entries(dict)) {
        if (val.includes(hr)) val = val.split(hr).join(en);
      }
      if (val !== node.nodeValue) node.nodeValue = val;
    }
  }
  document.addEventListener("DOMContentLoaded", () => {
    translateAutoLogout();
    setTimeout(translateAutoLogout, 150);
  });
})();

// --- TVHeadend translations ---
(function(){
  const tvhDict = {
    "TVHeadend integracija": "TVHeadend Integration",
    "Upiši donje adrese u TVHeadend klijentsku aplikaciju (npr.": "Enter the addresses below into your TVHeadend client app (e.g.",
    ") kako bi učitao TV kanale i EPG vodič.": ") to load TV channels and the EPG guide.",
    "TVHeadend Server adresa": "TVHeadend Server Address",
    "M3U Playlista (TVHeadend format)": "M3U Playlist (TVHeadend format)",
    "XMLTV EPG adresa": "XMLTV EPG Address",
    "Kopiraj": "Copy",
    "Kopirano!": "Copied!",
    "Brza provjera API ruta": "Quick API route check"
  };

  function translateTvhTab() {
    const tab = document.getElementById("tab-tvh");
    if (!tab) return;
    const isEn = (localStorage.getItem("lang") || localStorage.getItem("mlinktv_lang") || document.documentElement.lang || "hr").toLowerCase().startsWith("en");
    if (!isEn) return;

    const walker = document.createTreeWalker(tab, NodeFilter.SHOW_TEXT, null, false);
    let node;
    while ((node = walker.nextNode())) {
      let val = node.nodeValue;
      for (const [hr, en] of Object.entries(tvhDict)) {
        if (val.includes(hr)) val = val.split(hr).join(en);
      }
      if (val !== node.nodeValue) node.nodeValue = val;
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    translateTvhTab();
    setTimeout(translateTvhTab, 150);
  });
})();
