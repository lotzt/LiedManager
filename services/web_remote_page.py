"""Die Webseite der Fernsteuerung (HTML, CSS und JavaScript), im gleichen Design wie das Programm.

Alle Farben, Rundungen und Schriften kommen als ``values`` von außen (``ui/theme.py``) und werden in die Vorlagen
eingesetzt (Platzhalter ``__NAME__``). Es gibt keine fremden Quellen: Schriften sind die des Programms (Georgia/Arial),
Symbole sind eingebettete SVG-Grafiken – die Seite lädt nichts aus dem Internet.

Die Seite wird in ``server/remote.php`` eingebaut (siehe ``tools/build_remote_site.py``). Dort laufen alle Anfragen über
``remote.php?api=…`` und das Anmelde-Token reist im Header ``X-LM-Token`` (manche Hoster reichen ``Authorization`` nicht
an PHP weiter). Der Platzhalter ``__SELF__`` setzt remote.php beim Ausliefern selbst ein.
"""
import json

REQUIRED_VALUES = (
    "CARD_BG", "SURFACE", "SURFACE_LOW", "SURFACE_HOVER_TOP", "SURFACE_HOVER_BOTTOM", "SURFACE_PRESSED", "BORDER",
    "TRACK_BG", "TEXT_PRIMARY", "TEXT_SECONDARY", "TEXT_LABEL", "TEXT_MUTED", "ACCENT", "ACCENT_LIGHT", "ACCENT_GLOW",
    "ACCENT_DEEP", "ACCENT_BORDER", "ACCENT_TINT", "PILL_TEXT", "REC_RED", "REC_RUNNING_BG", "REC_TIME_RUNNING",
    "RADIUS", "PANEL_RADIUS", "FS", "FS_SMALL", "SERIF", "BODY", "BTN", "TRACK_NAME_COLOR",
)


ICONS = {'SEARCH': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>',
    'GEAR': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33h0a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51h0a1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82v0a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>',
    'PLAY': '<svg viewBox="0 0 24 24" fill="currentColor" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round" aria-hidden="true"><path d="M7 4.5v15l13-7.5z"/></svg>',
    'PAUSE': '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><rect x="6" y="5" width="4.5" height="14" rx="1"/><rect x="13.5" y="5" width="4.5" height="14" rx="1"/></svg>',
    'STOP': '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><rect x="4" y="4" width="16" height="16" rx="2.5"/></svg>',
    'CHECK': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>',
    'CLOSE': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>',
    'UP': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 15l6-6 6 6"/></svg>',
    'DOWN': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg>',
    'BELL': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 16.5V11a6 6 0 0 1 12 0v5.5l1.5 2h-15z"/><path d="M10 20.5a2 2 0 0 0 4 0"/></svg>',
    'CAMERA': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 8.5a2 2 0 0 1 2-2h2.4l1.4-2h6.4l1.4 2H19a2 2 0 0 1 2 2V17a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><circle cx="12" cy="12.8" r="3.4"/></svg>',
    'IMAGES': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="4.5" width="18" height="15" rx="2.5"/><circle cx="9" cy="10" r="1.7"/><path d="M21 16.5l-5-5-8.5 8"/></svg>',
    'LIST': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 6h11M9 12h11M9 18h11"/><circle cx="4.5" cy="6" r="1"/><circle cx="4.5" cy="12" r="1"/><circle cx="4.5" cy="18" r="1"/></svg>',
    'SONG': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 18V6l11-2v12"/><circle cx="6.5" cy="18" r="2.5"/><circle cx="17.5" cy="16" r="2.5"/></svg>',
    'PREV': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 6l-6 6 6 6"/></svg>',
    'NEXT': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 6l6 6-6 6"/></svg>'}

HTML = """<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, viewport-fit=cover">
<meta name="theme-color" content="__CARD_BG__">
<title>LiedManager – Fernsteuerung</title>
<meta name="application-name" content="LiedManager">
<meta name="apple-mobile-web-app-title" content="LiedManager">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<link rel="icon" type="image/png" sizes="32x32" href="/favicon-32.png">
<link rel="apple-touch-icon" sizes="180x180" href="/icon-180.png">
<link rel="manifest" href="/manifest.webmanifest">
<link rel="stylesheet" href="/app.css">
</head>
<body>

<main id="login" class="screen">
  <section class="card login-card">
    <h1>LiedManager</h1>
    <p class="muted">Fernsteuerung – bitte mit der PIN anmelden, die im Programm unter Einstellungen → Daten steht.</p>
    <input id="pin" type="password" autocomplete="current-password" placeholder="PIN" aria-label="PIN">
    <button id="loginBtn" class="primary" title="Anmelden">Anmelden</button>
    <p id="loginMsg" class="msg" role="alert"></p>
  </section>
</main>

<div id="app" class="screen" hidden>
  <header class="top">
    <div class="searchrow">
      <div class="field">
        <span class="field-icon">__ICON_SEARCH__</span>
        <input id="q" type="search" placeholder="Suche" autocomplete="off" aria-label="Lied suchen"
               title="Suche nach Liednummer (z. B. 12 oder p012), Titel oder Textstelle">
        <button id="planBtn" class="plan-btn" type="button" title="Vorgemerkte Lieder anzeigen" aria-label="Vorgemerkte Lieder" aria-expanded="false">__ICON_LIST__<span id="planCount" class="count" hidden></span></button>
      </div>
      <button id="gongBtn" class="round" title="Gong abspielen" aria-label="Gong">__ICON_BELL__</button>
      <button id="escBtn" class="round" title="Zurück: schließt zuerst das Beamer-Bild, dann das Kamera-Vollbild, sonst Audio und Suche (wie Esc im Programm)" aria-label="Zurück">__ICON_PREV__</button>
    </div>
    <div id="planDrop" class="plandrop" hidden>
      <ol id="planList"></ol>
      <p id="planEmpty" class="muted">Noch nichts vorgemerkt.</p>
      <button id="planClear" class="pill" type="button" title="Alle vorgemerkten Lieder entfernen">Liste leeren</button>
    </div>
    <div class="status">
      <select id="deviceSel" class="chip" title="Welcher Computer bedient wird" aria-label="Computer" hidden></select>
      <span id="conn" class="chip" title="Verbindung zum Programm">verbunden</span>
      <span id="beamerChip" class="chip" title="Was gerade auf dem Beamer zu sehen ist">Beamer: leer</span>
      <span id="recChip" class="chip recchip" title="Aufnahme läuft – steuern auf der Seite „Lied“" hidden></span>
    </div>
  </header>
  <p id="offlineNote" class="offlinenote" hidden>Programm aus – <b>vorgemerkte Lieder, Ansagen und Bilder</b> werden
    gespeichert und beim nächsten Start übernommen. Lieder suchen geht auch: antippen merkt sie vor. Alles andere geht
    erst, wenn das Programm läuft.</p>

  <section id="tab-song" class="tabpage">
    <ul id="results" class="list" hidden></ul>

    <div id="songArea" class="stack">
      <div id="songHead" hidden>
        <button id="songTitle" class="songtitle" type="button" title="Klicken: Liednummer ins Suchfeld übernehmen"></button>
        <div class="beamerrow">
          <button id="showBtn" class="pill big grow" title="Zeigt das Lied auf dem Beamer">Auf dem Beamer zeigen</button>
          <button id="closeBeamerBtn" class="round big" title="Schließt alles, was auf dem Beamer zu sehen ist" aria-label="Beamer schließen">__ICON_CLOSE__</button>
        </div>
      </div>

      <div id="audio" hidden>
        <div id="audioSelect" class="selectrow">
          <button id="a1" class="pill grow" hidden type="button">Piano</button>
          <button id="a2" class="pill grow" hidden type="button">GL3</button>
          <span id="noAudio" class="noaudio" hidden>Keine Audiodatei vorhanden</span>
        </div>
        <div id="player" class="panel" hidden>
          <button id="playBtn" class="round" title="Wiedergabe / Pause" aria-label="Wiedergabe oder Pause"><span class="i-play">__ICON_PLAY__</span><span class="i-pause">__ICON_PAUSE__</span></button>
          <div class="grow">
            <div id="trackName" class="track"></div>
            <input id="seek" type="range" min="0" max="100" step="0.1" value="0" title="Vor- und Zurückspulen" aria-label="Position">
          </div>
          <button id="stopBtn" class="icon" title="Wiedergabe beenden" aria-label="Wiedergabe beenden">__ICON_STOP__</button>
        </div>
      </div>

      <div id="songImgs" class="card" hidden>
        <div class="caption">Liedbilder – antippen zum Vergrößern</div>
        <div id="songThumbs" class="thumbs songthumbs"></div>
      </div>
    </div>

    <section id="recFold" class="card">
      <div class="cardhead"><h2 class="ctitle">Aufnahme</h2></div>
      <div id="recPanel" class="panel">
        <button id="recBtn" class="round" title="Aufnahme starten" aria-label="Aufnahme"><span id="recDot" class="recdot"></span></button>
        <div class="grow recmid">
          <input id="preacher" class="small" type="text" maxlength="80" placeholder="Prediger" aria-label="Prediger"
                 title="Name des Predigers – steht im Dateinamen der Aufnahme (Datum Prediger)">
          <span id="recTime" class="rectime" title="Dauer der laufenden Aufnahme">00:00</span>
        </div>
        <button id="saveBtn" class="icon" title="Aufnahme speichern" aria-label="Aufnahme speichern" disabled>__ICON_CHECK__</button>
      </div>
    </section>
    <div class="card nopad">
    <section id="pausePanel" class="pause">
      <div class="pauseHead">
        <button id="pauseTitle" class="ptitle" type="button" title="Klicken: Ansagen ein- oder ausklappen">Pausentimer</button>
        <input id="endTime" class="timeedit" type="time" aria-label="Endzeit der Pause" title="Endzeit der Pause (Uhrzeit ändern)">
        <button id="pauseBtn" class="round" title="Pausentimer starten" aria-label="Pausentimer starten oder beenden"><span class="i-play">__ICON_PLAY__</span><span class="i-pause">__ICON_STOP__</span></button>
        <button id="pauseChevron" class="chev" type="button" title="Ansagen ein- oder ausklappen" aria-label="Ansagen ein- oder ausklappen">__ICON_DOWN__</button>
      </div>
      <textarea id="lines" rows="11" cols="50" wrap="off" spellcheck="false" hidden placeholder="Ansagen – weitere Zeilen werden nur vorgemerkt" aria-label="Ansagen"
                title="Ansagen für die Pausenfolie – eine Zeile pro Ansage"></textarea>
      <p id="linesExtra" class="muted" hidden></p>
      <p id="pauseOffline" class="muted" hidden></p>
    </section>
    </div>
    <section id="galleryCard" class="card">
      <div class="cardhead">
        <h2 class="ctitle">Bilder auf dem Beamer</h2>
        <span id="imgBadge" class="badge" hidden>0</span>
        <button id="ablageToggle" class="chev" type="button" title="Ablage ein- oder ausklappen: Bilder, PDFs, Musik und Videos hinzufügen" aria-label="Ablage ein- oder ausklappen" aria-expanded="false">__ICON_DOWN__</button>
      </div>
      <div id="galleryInfo" class="muted">Keine Bilder</div>
      <div id="thumbs" class="thumbs"></div>
      <p id="noImages" class="muted" hidden>Noch keine Bilder – unten in der Ablage hinzufügen.</p>
      <div id="ablage" hidden>
      <div id="dateList" class="datelist" hidden></div>
      <p id="queueNote" class="muted" hidden></p>
      <div id="queueThumbs" class="thumbs queued" hidden></div>
      <div class="row">
        <label class="pill filebtn" title="Bilder, PDFs, PowerPoint, Musik oder Videos von diesem Gerät hinzufügen (bis 20 MB je Datei)">Hinzufügen
          <input id="upload" type="file" accept="image/*,application/pdf,.pptx,.ppt,.odp,audio/*,video/*" multiple hidden>
        </label>
        <label class="datefield" title="Leer: sofort in die Ablage. Mit Datum: für diesen Termin vormerken – kommt am Tag selbst in die Ablage und wird danach gelöscht">
          <span>Für Termin</span> <input id="uploadDate" type="date">
        </label>
        <button id="clearBtn" class="pill" title="Alle abgelegten Bilder entfernen">Alle entfernen</button>
      </div>
      <div class="row" id="queueRow" hidden>
        <button id="queueClearBtn" class="pill" title="Vorgemerkte Bilder auf dem Server verwerfen">Vorgemerkte verwerfen</button>
      </div>
      </div>
    </section>
    <section id="camFold" class="card">
      <div class="cardhead"><h2 class="ctitle">Kamera &amp; Mischer</h2></div>
    <div id="cams">
      <div id="camList"></div>
      <div class="row"><button id="camCloseBtn" class="pill" title="Alle Kamera-Vollbilder schließen">Kamera-Vollbild schließen</button></div>
    </div>
    <div id="atemCard" hidden>
      <div class="caption">ATEM-Mischer schalten</div>
      <div class="row">
        <button class="pill" data-atem="presentation" title="Auf den Präsentationskanal schalten">Präsentation</button>
        <button class="pill" data-atem="camera" title="Auf den Kamerakanal schalten">Kamera</button>
        <button class="pill" data-atem="default" title="Auf den Standardkanal schalten">Standard</button>
      </div>
    </div>
    <div id="mixerCard" hidden>
      <div class="caption">Mischpult (X AIR) <span id="mixerState" class="chip" title="Verbindung zum Mischpult">…</span></div>
      <p id="mixerOff" class="muted" hidden>Das Mischpult ist aus. Einschalten: LiedManager → Einstellungen → Mischpult → „Behringer X AIR“ (IP-Adresse eintragen).</p>
      <div id="mixerList"></div>
      <button id="mixerMuteAll" type="button" class="pill" title="Alle acht Kanäle stummschalten">Alles stumm</button>
    </div>
    </section>
    <details class="card fold" data-fold="more">
      <summary>Einstellungen</summary>
    <div id="reportsCard" class="sub" hidden>
      <div class="caption">Gemeldete Probleme</div>
      <div id="reportsList"></div>
      <div class="row"><button id="reportsClearBtn" class="pill" title="Alle gemeldeten Probleme löschen">Liste leeren</button></div>
    </div>
    <div class="sub">
      <div class="caption">Datenbank-Abgleich</div>
      <p id="syncStatus" class="muted">–</p>
      <div class="row"><button id="syncBtn" class="pill" title="Änderungen mit den anderen Geräten abgleichen">Jetzt abgleichen</button></div>
    </div>
    <div class="sub">
      <div class="caption">Programm</div>
      <p id="versionLabel" class="muted"></p>
      <div class="row"><button id="logoutBtn" class="pill" title="Auf diesem Gerät abmelden">Abmelden</button></div>
    </div>
      <div class="sub">
        <div class="caption">Textgröße</div>
        <div class="seg" id="sizeSeg" role="group" aria-label="Textgröße">
          <button type="button" data-size="1" title="Normale Schrift">Normal</button>
          <button type="button" data-size="1.12" title="Größere Schrift">Groß</button>
          <button type="button" data-size="1.25" title="Sehr große Schrift">Sehr groß</button>
        </div>
      </div>
      <div class="sub">
        <div class="caption">Bereiche</div>
        <div class="row"><button id="foldResetBtn" class="pill" type="button" title="Klappt alle Bereiche wieder in den Ausgangszustand">Ansicht zurücksetzen</button></div>
      </div>
    </details>
  </section>
</div>

<div id="viewer" class="viewer" hidden role="dialog" aria-label="Bild ansehen"><img alt=""><button id="viewerClose" class="round" aria-label="Schließen">__ICON_CLOSE__</button></div>
<div id="toast" class="toast" role="status" hidden></div>
<script src="/app.js"></script>
</body>
</html>
"""

CSS = """:root {
  --bg: __CARD_BG__; --surface: __SURFACE__; --surface-low: __SURFACE_LOW__;
  --hover-top: __SURFACE_HOVER_TOP__; --hover-bottom: __SURFACE_HOVER_BOTTOM__; --pressed: __SURFACE_PRESSED__;
  --border: __BORDER__; --track: __TRACK_BG__;
  --text: __TEXT_PRIMARY__; --text-2: __TEXT_SECONDARY__; --label: __TEXT_LABEL__; --muted: __TEXT_MUTED__;
  --accent: __ACCENT__; --accent-light: __ACCENT_LIGHT__; --accent-glow: __ACCENT_GLOW__; --accent-deep: __ACCENT_DEEP__;
  --accent-border: __ACCENT_BORDER__; --accent-tint: __ACCENT_TINT__; --pill-text: __PILL_TEXT__;
  --rec: __REC_RED__; --rec-bg: __REC_RUNNING_BG__; --rec-time: __REC_TIME_RUNNING__; --track-name: __TRACK_NAME_COLOR__;
  --radius: __RADIUS__px; --panel-radius: __PANEL_RADIUS__px; --fs: __FS__px; --fs-small: __FS_SMALL__px; --btn: __BTN__px;
  --serif: __SERIF__; --body: __BODY__;
  --panel: linear-gradient(180deg, var(--surface), var(--surface-low));
  --panel-hover: linear-gradient(180deg, var(--hover-top), var(--hover-bottom));
}
* { box-sizing: border-box; }
html { background: var(--bg); overflow-x: hidden; overscroll-behavior: none; touch-action: manipulation; }
body {
  margin: 0; background: var(--bg); color: var(--text); font-family: var(--body); font-size: var(--fs);
  padding: env(safe-area-inset-top) env(safe-area-inset-right) env(safe-area-inset-bottom) env(safe-area-inset-left);
  -webkit-text-size-adjust: 100%; overflow-x: hidden; overscroll-behavior: none; touch-action: manipulation;
  -webkit-user-select: none; user-select: none;
}
input, textarea { -webkit-user-select: text; user-select: text; }
[hidden] { display: none !important; }
svg { width: 1em; height: 1em; display: block; flex: none; }
.screen { width: 100%; max-width: 560px; margin: 0 auto; padding: 16px clamp(12px, 5vw, 24px) 40px; }   /* passt sich der Bildschirmbreite an */
h1 { font-family: var(--serif); font-weight: 600; font-size: 24px; margin: 0; letter-spacing: .2px; }
.muted { color: var(--muted); font-size: var(--fs-small); margin: 6px 0; }
.caption { font-size: var(--fs-small); font-weight: 500; color: var(--text-2); margin: 0 0 8px; display: block; }
.msg { min-height: 1.2em; color: var(--rec); font-size: var(--fs-small); margin: 8px 0 0; }
.grow { flex: 1 1 0; min-width: 0; }

.card, .panel {
  background: var(--panel); border: 1px solid var(--border); border-radius: var(--panel-radius);
}
.card { padding: 16px; margin: 0 0 12px; }
.panel { display: flex; align-items: center; gap: 12px; padding: 8px; min-height: 64px; }
.login-card { margin-top: 12vh; display: grid; gap: 12px; }
.login-card h1 { text-align: center; }

input[type=text], input[type=password], input[type=search], input[type=time], textarea {
  width: 100%; background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius);
  color: var(--text); font: inherit; padding: 0 12px; height: var(--btn); margin: 0; outline: none;
}
.login-card input { margin: 0; }
input[type=search] { -webkit-appearance: none; appearance: none; padding-left: 40px; }
input[type=search]::-webkit-search-cancel-button { -webkit-appearance: none; }
input.small { height: 32px; padding: 0 10px; background: var(--bg); }
textarea {
  /* volle Breite; Schrift, Zeilenhöhe und Höhe setzt layoutLines() wie im Programm: eine volle Zeile der Folie
     reicht genau bis zum rechten Rand, alle erlaubten Zeilen passen ohne Bildlauf */
  width: 100%; height: 238px; padding: 8px 12px; resize: none; overflow-x: auto; overflow-y: hidden; white-space: pre;
  overflow-wrap: normal; font-family: ui-monospace, "SF Mono", Menlo, Consolas, "Courier New", monospace;
  font-size: 11px; line-height: 20px; color: var(--text-2); letter-spacing: 0;
}
textarea.toowide, textarea.full { border-color: #E5503A; }
textarea.plan { height: auto; font-family: inherit; font-size: 16px; line-height: 24px; overflow-y: auto; }
#planPanel { margin-bottom: 8px; }
input[type=time] { color-scheme: dark; }
input::placeholder, textarea::placeholder { color: var(--muted); }
input:hover, textarea:hover { border-color: var(--accent-border); }
input:focus, textarea:focus { border-color: var(--accent); }
::selection { background: var(--accent-deep); color: var(--text); }

button { font: inherit; cursor: pointer; -webkit-tap-highlight-color: transparent; }
button:disabled { color: var(--muted); border-color: var(--border) !important; cursor: default; }
.row { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; margin: 12px 0 0; }
.row:first-child { margin-top: 0; }

.pill {
  color: var(--pill-text); background: var(--panel); border: 1px solid var(--accent-border); border-radius: calc(var(--btn) / 2);
  height: var(--btn); padding: 0 18px; font-weight: 500; display: inline-flex; align-items: center;
  justify-content: center; gap: 8px; flex: none;
}
.pill.grow { flex: 1 1 0; }
.pill.big, .round.big { height: 56px; }
.pill.big {
  border-radius: 28px; font-size: 17px; font-weight: 600; color: var(--bg); border-color: var(--accent-light);
  background: linear-gradient(180deg, var(--accent-light), var(--accent));
}
.pill.big:hover { color: var(--bg); border-color: var(--accent-glow); background: linear-gradient(180deg, var(--accent-glow), var(--accent-light)); }
.pill.big:active { color: var(--bg); background: var(--accent); }
.round.big { width: 56px; border-radius: 28px; }
.card.nopad { padding: 0 16px; }
.card .pause { border-top: 0; margin-top: 0; }
.card .panel { margin: 0; }
.pill:hover { border-color: var(--accent); color: var(--text); background: var(--panel-hover); }
.pill:active { border-color: var(--accent-light); background: var(--pressed); }
.pill.on { border-color: var(--accent); color: var(--text); background: var(--accent-tint); }
.pill svg { width: 16px; height: 16px; }
.pill:focus-visible, .primary:focus-visible, .round:focus-visible, .tab:focus-visible, .icon:focus-visible,
.songtitle:focus-visible, .ptitle:focus-visible, .chev:focus-visible { outline: 2px solid var(--accent-light); outline-offset: 2px; }
.primary {
  color: var(--bg); font-weight: 600; padding: 0 24px; height: var(--btn); border-radius: var(--radius);
  background: linear-gradient(180deg, var(--accent-light), var(--accent)); border: 1px solid var(--accent-light);
}
.primary:hover { background: linear-gradient(180deg, var(--accent-glow), var(--accent-light)); border-color: var(--accent-glow); }
.primary:active { background: var(--accent); }
.round {
  flex: none; width: var(--btn); height: var(--btn); border-radius: calc(var(--btn) / 2); padding: 0;
  display: inline-flex; align-items: center; justify-content: center; color: var(--accent-light); font-size: 18px;
  background: var(--panel); border: 1px solid var(--accent-border);
}
.round:hover { border-color: var(--accent); background: var(--panel-hover); }
.round:active { border-color: var(--accent-light); background: var(--pressed); }
.round.on { border-color: var(--accent); background: var(--accent-tint); }
.icon {
  flex: none; width: 36px; height: 36px; padding: 0; border: 0; background: transparent; color: var(--accent-light);
  border-radius: 18px; display: inline-flex; align-items: center; justify-content: center; font-size: 16px;
}
.icon:hover { background: var(--accent-tint); }
.icon:disabled { opacity: .35; background: transparent; }
.filebtn { cursor: pointer; }

/* Kopf: Suche, Reiter */
.top { position: sticky; top: 0; z-index: 5; background: var(--bg); padding: 0 0 12px; margin-bottom: 4px; }
.searchrow { display: flex; gap: 12px; align-items: center; }
.field { position: relative; flex: 1 1 0; min-width: 0; }
.field-icon { position: absolute; left: 13px; top: 50%; transform: translateY(-50%); color: var(--muted); font-size: 17px; pointer-events: none; display: flex; }
.tabs { display: flex; gap: 8px; margin-top: 12px; overflow-x: auto; scrollbar-width: none; }
.tabs::-webkit-scrollbar { display: none; }
.tab {
  flex: 1 1 0; justify-content: center; position: relative; display: inline-flex; align-items: center; gap: 7px; height: 36px; padding: 0 10px;
  color: var(--pill-text); background: var(--panel); border: 1px solid var(--accent-border); border-radius: 18px;
  font-size: 13px; font-weight: 500;
}
.tab svg { width: 16px; height: 16px; color: var(--accent-light); }
.tab:hover { border-color: var(--accent); color: var(--text); background: var(--panel-hover); }
.tab.on { color: var(--text); border-color: var(--accent); background: var(--accent-tint); }
.badge {
  min-width: 18px; height: 18px; padding: 0 5px; border-radius: 9px; background: var(--accent); color: #1A1210;
  font-size: 10px; font-weight: 700; display: inline-flex; align-items: center; justify-content: center;
}
.status { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; margin: 10px 0 0; }    /* klebt mit dem Kopf oben */
.recchip { color: var(--rec-time); border-color: var(--rec); display: inline-flex; align-items: center; gap: 6px; font-variant-numeric: tabular-nums; }
.recchip::before { content: ""; width: 8px; height: 8px; border-radius: 4px; background: var(--rec); }
.recchip.run::before { animation: pulse 1.6s ease-in-out infinite; }
.recchip.paused { color: var(--text-2); border-color: var(--accent-border); }
.recchip.paused::before { background: var(--accent); }
.chip {
  font-size: var(--fs-small); color: var(--text-2); border: 1px solid var(--border); border-radius: 14px;
  padding: 3px 10px; background: var(--surface);
}
select.chip { appearance: none; -webkit-appearance: none; cursor: pointer; font-family: inherit; }
.chip.bad { color: var(--rec); border-color: var(--rec); }
/* Programm aus: bedienbar bleiben nur Liedsuche, vorgemerkte Lieder, Ansagen und Bilder hochladen */
.offlinenote { margin: -4px 0 12px; padding: 10px 12px; border: 1px solid var(--rec); border-radius: 12px;
  color: var(--text-2); font-size: var(--fs-small); line-height: 1.4; }
body.offline #gongBtn, body.offline #escBtn, body.offline #songArea, body.offline #recPanel, body.offline #endTime,
body.offline #pauseBtn, body.offline #camFold, body.offline #recFold,
body.offline #thumbs, body.offline #clearBtn { opacity: .4; pointer-events: none; }
.chip.live { color: var(--accent-light); border-color: var(--accent-border); }

/* Lied */
.stack > * + * { margin-top: 12px; }
.songtitle {
  display: block; width: 100%; text-align: left; padding: 0; margin: 0 0 14px; border: 0; background: none; color: var(--text);
  font-family: var(--serif); font-weight: 700; font-size: 19px; line-height: 34px; height: 34px;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.songtitle .no { color: var(--accent-light); font-size: 28px; margin-right: 12px; font-variant-numeric: tabular-nums; }
.list button .no { display: inline-block; min-width: 4.2em; margin-right: 8px; color: var(--accent-light); font-weight: 600; font-variant-numeric: tabular-nums; }
.songtitle:hover { color: var(--accent-glow); }
.beamerrow, .selectrow { display: flex; gap: 12px; align-items: center; }
.noaudio { flex: 1; text-align: center; color: var(--muted); font-size: var(--fs); min-height: var(--btn); line-height: var(--btn); }
.list { list-style: none; margin: 0 0 12px; padding: 4px; display: grid; gap: 2px; background: var(--surface);
  border: 1px solid var(--accent); border-radius: var(--radius); }
.list button {
  width: 100%; text-align: left; color: var(--text); background: transparent; border: 1px solid transparent;
  border-radius: 8px; padding: 9px 10px;
}
.list button:hover { background: rgba(255,255,255,.04); border-color: var(--border); }
.list button:active, .list button.on { background: var(--accent-tint); color: var(--accent-light); border-color: var(--accent-border); }
.list .muted { padding: 8px 10px; margin: 0; }
.searching #songArea { display: none; }
.track { color: var(--track-name); font-size: var(--fs-small); font-weight: 500; margin: 0 0 6px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
input:not([type=range]):not([type=checkbox]):not([type=radio]), textarea, select { font-size: 16px; }
input[type=range] {
  -webkit-appearance: none; appearance: none; display: block; width: 100%; height: 20px; margin: 0; padding: 0; border: 0;
  background: transparent; cursor: pointer; --p: 0%;
}
input[type=range]::-webkit-slider-runnable-track {
  height: 4px; border-radius: 2px; background: linear-gradient(90deg, var(--accent) var(--p), var(--track) var(--p));
}
input[type=range]::-moz-range-track { height: 4px; border-radius: 2px; background: var(--track); }
input[type=range]::-moz-range-progress { height: 4px; border-radius: 2px; background: var(--accent); }
input[type=range]::-webkit-slider-thumb {
  -webkit-appearance: none; width: 12px; height: 12px; margin-top: -4px; border-radius: 6px; border: 0;
  background: var(--accent-light); box-shadow: 0 0 6px rgba(217,164,106,.55);
}
input[type=range]::-moz-range-thumb { width: 12px; height: 12px; border-radius: 6px; border: 0; background: var(--accent-light); }

#mixerMuteAll { margin-top: 14px; width: 100%; justify-content: center; border-color: #C0504D; color: #F0B8B6; }
#reportsList details { margin: 8px 0; }
#reportsList pre { white-space: pre-wrap; word-break: break-word; font-size: 12px; }
.mixrow { display: grid; grid-template-columns: 44% 1fr 52px; gap: 10px; align-items: center; margin: 10px 0 0; }
.mixrow .pill { justify-content: flex-start; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.mixrow .pill.muted { border-color: #C0504D; color: #F0B8B6; background: rgba(192,80,77,.16); }
.mixdb { text-align: right; font-size: var(--fs-small); color: var(--muted); font-variant-numeric: tabular-nums; }

/* Aufnahme */
.recmid { display: flex; gap: 8px; align-items: center; }
.recmid .small { flex: 1 1 0; }
.rectime { font-variant-numeric: tabular-nums; color: var(--muted); font-size: var(--fs); font-weight: 600; min-width: 44px; text-align: right; }
.rectime.run { color: var(--rec-time); }
.recdot {
  display: block; width: 14px; height: 14px; border-radius: 7px;
  background: radial-gradient(circle at 35% 30%, var(--accent-light), var(--accent-deep));
}
#recBtn.paused .recdot { background: radial-gradient(circle at 35% 30%, var(--accent-glow), var(--accent)); box-shadow: 0 0 9px rgba(192,138,83,.45); }
#recBtn.run { background: var(--rec-bg); border-color: var(--accent); }
#recBtn.run:hover { border-color: var(--rec); }
#recBtn.run .recdot {
  background: radial-gradient(circle at 35% 30%, #FF9078, #E5503A); box-shadow: 0 0 12px rgba(240,101,74,.7);
  animation: pulse 1.6s ease-in-out infinite;
}
@keyframes pulse { 0%, 100% { opacity: .65; } 50% { opacity: 1; } }
@media (prefers-reduced-motion: reduce) { #recBtn.run .recdot { animation: none; } }

/* Pausentimer */
.pause { border-top: 1px solid var(--border); margin-top: 12px; }
.pauseHead { display: flex; align-items: center; gap: 12px; min-height: 64px; }
.ptitle {
  flex: 1 1 0; min-width: 0; text-align: left; padding: 0; border: 0; background: none; color: var(--label);
  font-size: var(--fs); font-weight: 500; height: 64px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.ptitle.run { color: var(--rec-time); font-variant-numeric: tabular-nums; }
input.timeedit { width: 84px; flex: none; text-align: center; padding: 0 8px; font-weight: 600; color: var(--accent); font-variant-numeric: tabular-nums; }
.chev { flex: none; border: 0; background: none; color: var(--muted); padding: 6px; font-size: 16px; display: flex; }
.chev:hover { color: var(--text); }
.pause textarea { margin: 0 0 4px; tab-size: 1; -moz-tab-size: 1; }   /* Tab so schmal wie auf der Folie */

/* Bilder, Kamera */
.thumbs { display: grid; grid-template-columns: repeat(auto-fill, minmax(112px, 1fr)); gap: 10px; }
.thumb {
  position: relative; padding: 0; overflow: hidden; border-radius: var(--radius); background: var(--surface);
  border: 2px solid var(--border); aspect-ratio: 16 / 10;
}
.thumb:hover { border-color: var(--accent-border); }
.thumb.on { border-color: var(--accent); background: var(--accent-tint); }
.thumb img { width: 100%; height: 100%; object-fit: contain; display: block; }
.thumb .no { position: absolute; left: 6px; bottom: 5px; font-size: 11px; color: var(--text); background: rgba(26,24,23,.78); border-radius: 8px; padding: 1px 7px; }
.thumb .del {
  position: absolute; right: 5px; top: 5px; width: 26px; height: 26px; border-radius: 13px; line-height: 22px;
  color: var(--text-2); background: rgba(26,24,23,.82); border: 1px solid var(--accent-border); padding: 0;
}
.thumbs.queued { margin: 4px 0 12px; }
.planlist { margin: 0 0 8px; padding: 0 0 0 26px; color: var(--text-2); font-size: var(--fs-small); line-height: 1.6; }
.planlist .missing { color: var(--rec); }
#planPanel.closed .planlist { display: none; }
#results li { display: flex; align-items: center; gap: 8px; }
#results li > button:first-child { flex: 1; min-width: 0; }
#results .add {
  flex: none; width: 34px; height: 34px; border-radius: 17px; padding: 0; text-align: center; font-size: 20px; line-height: 30px;
  color: var(--accent-light); background: none; border: 1px solid var(--accent-border);
}
#results .add:hover { border-color: var(--accent); color: var(--text); }
.list.suggest { margin: 0 0 8px; max-height: 240px; overflow-y: auto; }
.thumb .del:hover { color: var(--text); border-color: var(--accent); }
.cam { display: flex; align-items: center; gap: 12px; justify-content: space-between; padding: 8px 0; }
.cam + .cam { border-top: 1px solid var(--border); }
.cam .name { font-weight: 500; }
.viewer { position: fixed; inset: 0; z-index: 30; background: rgba(10,8,7,.97); display: flex; align-items: center; justify-content: center; }
.viewer img { max-width: 100%; max-height: 100%; object-fit: contain; }
.viewer .round { position: absolute; top: calc(12px + env(safe-area-inset-top)); right: 12px; }
.thumbs.queued .thumb img, .songthumbs .thumb img { cursor: zoom-in; }
.datefield { display: inline-flex; align-items: center; gap: 6px; color: var(--muted); font-size: var(--fs-small); }
.datefield input { background: var(--surface, transparent); color: var(--text); border: 1px solid var(--border); border-radius: 12px; padding: 8px 10px; font: inherit; }
.planlist { margin: 10px 0; }
.planrow { display: flex; justify-content: space-between; align-items: center; gap: 8px; padding: 6px 4px; border-top: 1px solid var(--border); font-size: var(--fs-small); }
.sb { min-width: 32px; height: 32px; border-radius: 16px; border: 1px solid var(--border); background: transparent; color: var(--text); font-size: 18px; line-height: 1; padding: 0 8px; }
.queued { display: block; }
.qhead { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin: 12px 0 6px; font-size: var(--fs-small); }
.qhead strong { flex: 1 1 auto; }
.qhead input { background: var(--surface, transparent); color: var(--text); border: 1px solid var(--border); border-radius: 10px; padding: 4px 8px; height: 36px; width: auto; }
.fold { padding: 0; }
.fold > summary { list-style: none; cursor: pointer; padding: 14px 16px; display: flex; align-items: center; gap: 8px; font-size: var(--fs-small); color: var(--label); }
.fold > summary::-webkit-details-marker { display: none; }
.fold > summary::after { content: ''; margin-left: auto; width: 8px; height: 8px; border-right: 2px solid var(--muted); border-bottom: 2px solid var(--muted); transform: rotate(45deg); transition: transform .15s; }
.fold[open] > summary::after { transform: rotate(-135deg); }
.fold > :not(summary) { margin-left: 16px; margin-right: 16px; }
.fold > :last-child { margin-bottom: 16px; }
.fold .sub + .sub { margin-top: 14px; }
.fold .sub, .fold #cams, .fold #atemCard, .fold #mixerCard { margin-top: 10px; }
.fold #thumbs { margin-top: 10px; }
.row.oneline { flex-wrap: nowrap; }
.row.oneline .pill { flex: 1 1 0; min-width: 0; padding-left: 8px; padding-right: 8px; }
.ctitle { margin: 0; font-size: var(--fs); font-weight: 500; color: var(--text); flex: 1; }
.cardhead { display: flex; align-items: center; gap: 10px; margin: 0 0 12px; min-height: 28px; }
#galleryCard .cardhead { margin-bottom: 8px; }
#galleryInfo { margin: 0 0 12px; font-size: var(--fs-small); cursor: pointer; }
#thumbs { margin-bottom: 4px; }
#ablage { margin-top: 14px; padding-top: 14px; border-top: 1px solid var(--border); }
#ablage .row { margin-top: 12px; }
#ablageToggle { padding: 8px; margin: -8px -8px -8px 0; }
#ablageToggle.open svg { transform: rotate(180deg); }
#recFold .panel { border: 0; background: none; padding: 0; min-height: 0; }
#camFold #cams { margin: 0; }
#camFold #atemCard, #camFold #mixerCard { margin: 18px 0 0; }
#camFold #camList:not(:empty) { margin-bottom: 4px; }
#camFold .caption { margin-bottom: 10px; }
#camFold #camList:empty + .row, #camFold #camList:empty { display: none; }
.thumb { touch-action: manipulation; -webkit-touch-callout: none; user-select: none; -webkit-user-select: none; transition: transform .12s, border-color .12s; }
.thumb.dragging { z-index: 3; opacity: .85; transform: scale(1.05); box-shadow: 0 10px 24px rgba(0,0,0,.5); transition: none; }
.thumb.over { border-color: var(--accent); background: var(--accent-tint); }
.plan-btn { position: absolute; right: 5px; top: 50%; transform: translateY(-50%); width: 40px; height: 40px; border-radius: 20px; border: 0; background: none; color: var(--muted); display: flex; align-items: center; justify-content: center; font-size: 19px; padding: 0; }
.plan-btn svg { width: 20px; height: 20px; }
.plan-btn.has, .plan-btn.on { color: var(--accent-light); }
.plan-btn.on { background: var(--accent-tint); }
.plan-btn .count { position: absolute; right: 1px; bottom: 2px; min-width: 17px; height: 17px; border-radius: 9px; padding: 0 4px; background: var(--accent); color: #1A1210; font-size: 11px; font-weight: 700; display: flex; align-items: center; justify-content: center; }
#q { padding-right: 52px; }
.plandrop { margin-top: 10px; padding: 8px 12px 12px; background: var(--panel); border: 1px solid var(--border); border-radius: var(--panel-radius); max-height: 58vh; overflow-y: auto; }
#planList { list-style: none; margin: 0; padding: 0; }
#planList li { display: flex; align-items: center; gap: 6px; border-bottom: 1px solid var(--border); }
#planList li:last-child { border-bottom: 0; }
.planpick { flex: 1 1 0; min-width: 0; display: flex; align-items: baseline; gap: 14px; text-align: left; background: none; border: 0; color: var(--text); padding: 12px 4px; font-size: var(--fs); }
.planpick .no { font-family: var(--serif); color: var(--accent-light); min-width: 54px; font-size: calc(var(--fs) * 1.1); }
.planpick .ti { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
#planList li.missing .ti { color: #E0806A; }
#planEmpty { margin: 8px 4px 4px; }
#planClear { margin-top: 10px; width: 100%; justify-content: center; }
.seg { display: flex; gap: 6px; }
.seg button { flex: 1 1 0; height: 38px; border-radius: 19px; border: 1px solid var(--border); background: none; color: var(--text-2); font-size: var(--fs-small); padding: 0 6px; }
.seg button.on { border-color: var(--accent); color: var(--accent-light); background: var(--accent-tint); }
#mixerList { display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); gap: 4px; align-items: start; }
.mixrow { display: flex; flex-direction: column; align-items: center; gap: 6px; margin: 0; grid-template-columns: none; min-width: 0; }
.mixrow .mixdb { order: 1; font-size: 11px; color: var(--muted); min-height: 14px; }
.mixrow input[type=range] { order: 2; width: 150px; height: 36px; transform: rotate(-90deg); margin: 57px -57px; flex: none; }
.mixrow .pill { order: 3; width: 100%; justify-content: center; padding: 0; height: 36px; font-size: 14px; }
.mixrow .mixname { order: 4; font-size: 11px; color: var(--text-2); max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; text-align: center; min-height: 14px; }
.ptitle2 { flex: 1; font-size: var(--fs-body, 16px); color: var(--text); }
#pauseQuick .pauseHead { display: flex; align-items: center; gap: 10px; }
#pauseBtn2 .i-pause { display: none; }
#pauseBtn2.running .i-play { display: none; }
#pauseBtn2.running .i-pause { display: flex; }
#pauseBtn2 span { display: flex; }
body.offline #pauseQuick { opacity: .4; pointer-events: none; }
.datelist { margin: 10px 0; display: grid; gap: 10px; }
.plancard { border: 1px solid var(--border); border-radius: 12px; padding: 8px 10px; }
.planhead { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; font-size: var(--fs-small); }
.planhead strong { flex: 1 1 100%; }
.planhead input { flex: 1; min-width: 0; background: var(--surface, transparent); color: var(--text); border: 1px solid var(--border); border-radius: 10px; padding: 4px 8px; height: 36px; }
.planfiles { margin: 8px 0 0; padding: 0; list-style: none; font-size: var(--fs-small); }
.planfiles li { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 4px 0; border-top: 1px solid var(--border); }
.planfiles .fn { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; }
.planfiles .ft { display: flex; gap: 4px; flex: none; }
.planrow .del2 { width: 30px; height: 30px; border-radius: 15px; border: 1px solid var(--border); background: transparent; color: var(--text); font-size: 18px; }
.thumb .kind { position: absolute; left: 6px; top: 5px; font-size: 11px; color: var(--text); background: rgba(26,24,23,.78); border-radius: 8px; padding: 1px 7px; }
.thumb .mv { position: absolute; bottom: 4px; width: 30px; height: 26px; padding: 0; font-size: 20px; line-height: 22px; color: var(--text); background: rgba(26,24,23,.82); border: 1px solid var(--border); border-radius: 13px; }
.thumb .mv.back { right: 38px; }
.thumb .mv.fwd { right: 6px; }
.thumb .mv:hover { border-color: var(--accent); }
.thumb .mediaTxt { display: flex; align-items: center; justify-content: center; height: 100%; padding: 6px; font-size: 12px; text-align: center; word-break: break-all; color: var(--muted); }
.songthumbs { grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); }
.toast {
  position: fixed; left: 50%; bottom: calc(18px + env(safe-area-inset-bottom)); transform: translateX(-50%);
  max-width: min(92vw, 520px); background: var(--surface); color: var(--text); border: 1px solid var(--accent-border);
  border-radius: var(--radius); padding: 10px 16px; font-size: var(--fs-small); z-index: 20;
}
.toast.bad { border-color: var(--rec); }
#playBtn .i-pause, #pauseBtn .i-pause { display: none; }
#playBtn.playing .i-play, #pauseBtn.running .i-play { display: none; }
#playBtn.playing .i-pause, #pauseBtn.running .i-pause { display: flex; }
#playBtn span, #pauseBtn span { display: flex; }
#player { margin-top: 12px; }
.chev svg { transition: transform .15s; }
.chev.open svg { transform: rotate(180deg); }
.searching #planTiles { display: none; }
/* nächste vorgemerkte Lieder als Kacheln */
.tiles { display: grid; gap: 8px; }
.tiles .caption { margin: 0; }
.tile {
  display: flex; align-items: center; gap: 12px; min-height: 52px; padding: 8px 14px; text-align: left; width: 100%;
  color: var(--text); background: var(--panel); border: 1px solid var(--accent-border); border-radius: var(--panel-radius);
}
.tile:hover { border-color: var(--accent); background: var(--panel-hover); }
.tile:active { border-color: var(--accent-light); background: var(--pressed); }
.tile.on { border-color: var(--accent); background: var(--accent-tint); }
.tile .no { flex: none; min-width: 3.4em; font-family: var(--serif); font-weight: 700; font-size: 20px; color: var(--accent-light); font-variant-numeric: tabular-nums; }
.tile .ti { flex: 1 1 0; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tile.missing .ti { color: var(--rec); }
body.offline #planTiles { opacity: .4; pointer-events: none; }
"""

JS = r"""(function () {
  'use strict';
  var TOKEN_KEY = 'lm_token';
  var DEVICE_KEY = 'lm_device';
  var device = '';
  try { device = localStorage.getItem(DEVICE_KEY) || ''; } catch (e) {}
  var RELAY = '__RELAY__';      // leer = Programm direkt; sonst Name des PHP-Skripts auf der Website
  var token = '';
  try { token = localStorage.getItem(TOKEN_KEY) || ''; } catch (e) { token = ''; }
  var state = null;
  var thumbKeys = '';
  var thumbUrls = [];
  var planSig = '';
  var songImgKey = '';
  var songImgUrls = [];
  var searchTimer = null;
  var searchSeq = 0;
  var pollTimer = null;
  var seeking = false;
  var toastTimer = null;
  var beamerNames = { none: 'leer', song: 'Lied', gallery: 'Bilder', camera: 'Kamera', pause: 'Pausenfolie' };

  function $(id) { return document.getElementById(id); }
  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) { node.className = cls; }
    if (text !== undefined) { node.textContent = text; }
    return node;
  }
  function mmss(sec) {
    sec = Math.max(0, Math.round(sec));
    var m = Math.floor(sec / 60), s = sec % 60;
    return (m < 10 ? '0' : '') + m + ':' + (s < 10 ? '0' : '') + s;
  }
  function toast(message, bad) {
    var box = $('toast');
    box.textContent = message;
    box.className = 'toast' + (bad ? ' bad' : '');
    box.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { box.hidden = true; }, bad ? 4500 : 2200);
  }

  function apiUrl(path) {
    if (!RELAY) { return path; }
    var rest = path.replace(/^\/api\//, '');
    var cut = rest.indexOf('?');
    var name = cut < 0 ? rest : rest.slice(0, cut);
    var extra = cut < 0 ? '' : '&' + rest.slice(cut + 1);
    return RELAY + '?api=' + name + extra;
  }

  function request(method, path, body, raw) {
    var headers = {};
    if (token) {
      if (RELAY) { headers['X-LM-Token'] = token; } else { headers['Authorization'] = 'Bearer ' + token; }
    }
    if (device) { headers['X-LM-Device'] = device; }
    var init = { method: method, headers: headers, cache: 'no-store' };
    if (raw) {
      init.body = raw;
    } else if (body !== undefined) {
      headers['Content-Type'] = 'application/json';
      init.body = JSON.stringify(body);
    }
    return fetch(apiUrl(path), init).then(function (res) {
      if (res.status === 401 && path !== '/api/login') {
        showLogin();
        throw new Error('Bitte anmelden.');
      }
      if (res.ok && (path.indexOf('/api/thumb/') === 0 || path.indexOf('/api/songimg/') === 0 || path.indexOf('/api/inbox_img/') === 0)) { return res.blob(); }
      return res.json().catch(function () { return {}; }).then(function (data) {
        if (!res.ok) {
          var err = new Error(data.error || ('Fehler ' + res.status));
          err.status = res.status;
          throw err;
        }
        return data;
      });
    });
  }

  function act(name, args, quiet) {
    return request('POST', '/api/' + name, args || {}).then(function (data) {
      refresh();
      return data;
    }).catch(function (err) {
      if (!quiet) { toast(err.message, true); }
      throw err;
    });
  }
  function actQuiet(name, args) { act(name, args).catch(function () {}); }

  /* ---------------- Anmeldung ---------------- */
  function showLogin() {
    token = '';
    try { localStorage.removeItem(TOKEN_KEY); } catch (e) {}
    clearInterval(pollTimer);
    pollTimer = null;
    $('app').hidden = true;
    $('login').hidden = false;
    $('pin').value = '';
    $('pin').focus();
  }
  var deviceSig = '';
  function refreshDevices() {
    return request('GET', '/api/devices').then(function (r) {
      var list = r.devices || [];
      var names = list.map(function (d) { return d.name; });
      if (!device || names.indexOf(device) < 0) { device = r.current || names[0] || ''; }
      var sel = $('deviceSel');
      var sig = device + '|' + list.map(function (d) { return d.name + (d.online ? '+' : '-'); }).join(',');
      if (sig === deviceSig) { return; }
      deviceSig = sig;
      sel.textContent = '';
      list.forEach(function (d) {
        var opt = el('option', '', d.name + (d.online ? '' : ' (aus)'));
        opt.value = d.name;
        if (d.name === device) { opt.selected = true; }
        sel.appendChild(opt);
      });
      sel.hidden = list.length < 2;
    }).catch(function () {});
  }
  on('deviceSel', 'change', function () {
    device = $('deviceSel').value;
    try { localStorage.setItem(DEVICE_KEY, device); } catch (e) {}
    location.reload();
  });
  function showApp() {
    $('login').hidden = true;
    $('app').hidden = false;
    refreshDevices();
    setInterval(function () { if (!document.hidden) { refreshDevices(); } }, 15000);   // neue oder ausgeschaltete Computer nachführen
    refresh();
    if (!pollTimer) { pollTimer = setInterval(function () { if (!document.hidden) { refresh(); } }, 1000); }
  }
  function login() {
    var pin = $('pin').value;
    $('loginMsg').textContent = '';
    $('loginBtn').disabled = true;
    request('POST', '/api/login', { pin: pin }).then(function (data) {
      token = data.token;
      try { localStorage.setItem(TOKEN_KEY, token); } catch (e) {}
      showApp();
    }).catch(function (err) {
      $('loginMsg').textContent = err.message;
    }).then(function () { $('loginBtn').disabled = false; });
  }

  /* ---------------- Zustand holen und anzeigen ---------------- */
  var reportsLoaded = false;
  function refresh() {
    return request('GET', '/api/state').then(function (s) {
      state = s;
      setConn(true);
      showQueue(0);
      render(s);
      if (!reportsLoaded) { reportsLoaded = true; refreshReports(); }
    }).catch(function (err) {
      var offline = err.status === undefined || err.status === 503 || err.status === 504;
      if (offline && err.message !== 'Bitte anmelden.') { setConn(false); refreshQueue(); loadOfflinePause(); loadOfflinePlan(); loadOfflinePlans(); }
    });
  }
  /* Bilder, die hochgeladen wurden, während das Programm nicht lief, warten auf dem Server */
  function showQueue(n) {
    $('queueNote').hidden = !n;
    $('queueRow').hidden = !n;
    if (n) {
      $('queueNote').textContent = n + (n === 1 ? ' Bild ist' : ' Bilder sind') +
        ' vorgemerkt und werden beim nächsten Start des Programms übernommen.';
    }
  }
  function renderReports(list) {
    var box = $('reportsList');
    $('reportsCard').hidden = !(list && list.length);
    box.textContent = '';
    (list || []).forEach(function (r) {
      var item = el('details', '');
      var head = el('summary', '', new Date(r.created * 1000).toLocaleString('de-DE') + ' · ' + r.title +
        (Number(r.n) > 1 ? ' (' + r.n + '×)' : ''));
      item.appendChild(head);
      item.appendChild(el('pre', 'muted', 'Version ' + r.version + ' · ' + r.system + '\n' + (r.detail || '')));
      box.appendChild(item);
    });
  }
  function refreshReports() {
    return request('GET', '/api/reports').then(function (r) { renderReports(r.reports); }).catch(function () {});
  }
  $('reportsClearBtn').addEventListener('click', function () {
    request('POST', '/api/reports_clear', {}).then(function () { renderReports([]); })
      .catch(function (err) { toast(err.message, true); });
  });
  /* Programm aus: Ansagen trotzdem bearbeiten – sie werden auf dem Server vorgemerkt und beim nächsten Start übernommen */
  var offlinePauseAt = 0;
  function loadOfflinePause() {
    if (Date.now() - offlinePauseAt < 5000) { return; }
    offlinePauseAt = Date.now();
    request('GET', '/api/pause').then(function (r) {
      var last = r.last || {};
      if (last.max_lines) { maxLines = last.max_lines; maxChars = last.max_chars || 0; pauseFit = last.fit || null; }
      var src = r.pending || last;
      if (document.activeElement !== $('lines') && !$('lines').dataset.dirty) { $('lines').value = (src.lines || []).join('\n'); lastFit = $('lines').value; }
      if (last.end) { $('endTime').value = last.end; }          // nur anzeigen: die Endzeit wird nicht vorgemerkt
      $('pauseOffline').textContent = 'Deine Änderungen sind vorgemerkt.';
      $('pauseOffline').hidden = !r.pending;
      layoutLines();
    }).catch(function () {});
  }
  var queueSig = '', queueUrls = [];
  function queueParts(name) {
    var m = /^@(\d{4}-\d{2}-\d{2})@(.*)$/.exec(name);
    return m ? { day: m[1], plain: m[2] } : { day: '', plain: name };
  }
  function dayLabel(iso) {
    var d = new Date(iso + 'T12:00:00');
    return ['So', 'Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa'][d.getDay()] + ' ' + ('0' + d.getDate()).slice(-2) + '.' + ('0' + (d.getMonth() + 1)).slice(-2) + '.' + d.getFullYear();
  }
  function renderQueue(items) {
    var sig = JSON.stringify(items || []);
    if (sig === queueSig) { return; }
    queueSig = sig;
    queueUrls.forEach(function (u) { URL.revokeObjectURL(u); });
    queueUrls = [];
    var box = $('queueThumbs');
    box.textContent = '';
    box.hidden = !(items && items.length);
    var groups = {};
    (items || []).forEach(function (it) {
      var day = queueParts(it.name).day;
      (groups[day] = groups[day] || []).push(it);
    });
    Object.keys(groups).sort().forEach(function (day) {     // „sofort“ (leer) zuerst, dann nach Datum
      var group = groups[day];
      var head = el('div', 'qhead');
      head.appendChild(el('strong', '', day ? 'Für ' + dayLabel(day) : 'Sofort in die Ablage'));
      head.appendChild(el('span', 'muted', group.length + (group.length === 1 ? ' Datei' : ' Dateien')));
      var date = el('input');
      date.type = 'date';
      date.value = day;
      date.title = day ? 'Termin dieser Dateien ändern (leeren: sofort in die Ablage)' : 'Diesen Dateien einen Termin geben';
      date.dataset.qdate = day;
      head.appendChild(date);
      box.appendChild(head);
      var grid = el('div', 'thumbs');
      group.forEach(function (it, i) {
        var plain = queueParts(it.name).plain;
        var tile = el('div', 'thumb');
        tile.title = plain + ' – vorgemerkt, kommt beim nächsten Programmstart. Antippen zeigt das Bild groß auf dem Handy';
        var img = el('img');
        img.alt = plain;
        var isMedia = /\.(mp3|m4a|aac|wav|ogg|opus|flac|mp4|mov|m4v|webm|mkv|avi|pdf|pptx|ppt|odp)$/i.test(plain);
        tile.appendChild(isMedia ? el('div', 'mediaTxt', plain) : img);
        var del = el('button', 'del', '×');
        del.type = 'button';
        del.title = 'Dieses Bild nicht mehr vormerken';
        del.dataset.qdel = String(it.id);
        tile.appendChild(del);
        tile.appendChild(el('span', 'no', String(i + 1)));
        [-1, 1].forEach(function (dir) {
          if ((dir < 0 && i === 0) || (dir > 0 && i === group.length - 1)) { return; }
          var mv = el('button', 'mv ' + (dir < 0 ? 'back' : 'fwd'), dir < 0 ? '‹' : '›');
          mv.type = 'button';
          mv.title = dir < 0 ? 'Eine Stelle nach vorn' : 'Eine Stelle nach hinten';
          mv.dataset.qmv = String(it.id);
          mv.dataset.dir = String(dir);
          tile.appendChild(mv);
        });
        grid.appendChild(tile);
        if (isMedia) { return; }
        request('GET', '/api/inbox_img/' + it.id).then(function (blob) {
          var url = URL.createObjectURL(blob);
          queueUrls.push(url);
          img.src = url;
        }).catch(function () {});
      });
      box.appendChild(grid);
    });
  }
  function refreshQueue() {
    return request('GET', '/api/inbox').then(function (r) {
      showQueue(r.pending || 0);
      renderQueue(r.items || []);
    }).catch(function () {});
  }
  function setConn(ok) {
    var chip = $('conn');
    chip.textContent = ok ? 'verbunden' : 'getrennt';
    chip.className = 'chip' + (ok ? '' : ' bad');
    document.body.classList.toggle('offline', !ok);
    $('offlineNote').hidden = ok;
  }

  function render(s) {
    var beamer = $('beamerChip');
    beamer.textContent = 'Beamer: ' + (beamerNames[s.beamer] || s.beamer);
    beamer.className = 'chip' + (s.beamer !== 'none' ? ' live' : '');
    renderSong(s);
    renderRecording(s.recording);
    renderImages(s);
    renderCameras(s);
    renderPause(s.pause);
    if (s.plan) { renderPlan(s.plan); }
    $('syncStatus').textContent = s.sync.enabled ? s.sync.status : 'Aus – im Programm unter Einstellungen → Lieder einrichten.';
    $('syncBtn').disabled = !s.sync.enabled;
    $('versionLabel').textContent = 'LiedManager ' + s.version;
  }

  function renderSong(s) {
    var song = s.song;
    $('songHead').hidden = !song;
    $('audio').hidden = !song;
    if (!song) { renderSongImages(0, ''); return; }
    renderSongImages(song.images || 0, String(song.nummer));
    var head = $('songTitle');
    head.textContent = '';
    head.appendChild(el('span', 'no', String(song.nummer)));
    if (song.titel) { head.appendChild(document.createTextNode(song.titel)); }
    var any = false;
    [0, 1].forEach(function (i) {
      var btn = $('a' + (i + 1));
      var info = song.audio[i];
      btn.hidden = !info || !info.available;
      if (info) { btn.textContent = info.name; }
      any = any || (!!info && info.available);
      btn.classList.toggle('on', s.audio.active && s.audio.slot === i);
    });
    $('noAudio').hidden = any;
    $('player').hidden = !s.audio.active;
    if (s.audio.active) {
      $('playBtn').classList.toggle('playing', s.audio.playing);
      $('trackName').textContent = s.audio.track || '';
      if (!seeking) { setSeek(Math.round(s.audio.progress * 1000) / 10); }
    }
  }
  function renderSongImages(count, number) {
    var key = number + '/' + count;
    $('songImgs').hidden = !count;
    if (key === songImgKey) { return; }
    songImgKey = key;
    songImgUrls.forEach(function (u) { URL.revokeObjectURL(u); });
    songImgUrls = [];
    var box = $('songThumbs');
    box.textContent = '';
    for (var i = 0; i < count; i++) {
      (function (n) {
        var tile = el('button', 'thumb');
        tile.type = 'button';
        tile.title = 'Bild ' + (n + 1) + ' vergrößern';
        var img = el('img');
        img.alt = 'Liedbild ' + (n + 1);
        tile.appendChild(img);
        tile.appendChild(el('span', 'no', String(n + 1)));
        box.appendChild(tile);
        /* zuerst aus dem Datenbank-Abgleich (Server, geht ohne Programm), sonst vom Programm */
        request('GET', '/api/songimg/' + n + '?k=' + encodeURIComponent(number)).catch(function () {
          return request('GET', '/api/thumb/' + (1000 + n));
        }).then(function (blob) {
          if (key !== songImgKey) { return; }
          var url = URL.createObjectURL(blob);
          songImgUrls.push(url);
          img.src = url;
        }).catch(function () {});
      })(i);
    }
  }
  function setSeek(percent) {
    $('seek').value = String(percent);
    $('seek').style.setProperty('--p', percent + '%');
  }

  function renderRecording(rec) {
    var running = rec.state === 'rec';
    var btn = $('recBtn');
    btn.classList.toggle('run', running);
    btn.classList.toggle('paused', rec.state === 'paused');
    btn.title = rec.state === 'idle' ? 'Aufnahme starten' : (running ? 'Aufnahme pausieren' : 'Aufnahme fortsetzen');
    $('saveBtn').disabled = rec.state === 'idle';
    $('recTime').textContent = mmss(rec.seconds);
    $('recTime').classList.toggle('run', running);
    var chip = $('recChip');
    chip.hidden = rec.state === 'idle';
    chip.className = 'chip recchip' + (running ? ' run' : ' paused');
    chip.textContent = (running ? 'Aufnahme ' : 'Pause ') + mmss(rec.seconds);
  }

  function todayIso() {
    var d = new Date();
    return d.getFullYear() + '-' + ('0' + (d.getMonth() + 1)).slice(-2) + '-' + ('0' + d.getDate()).slice(-2);
  }
  function smallBtn(text, title, data) {
    var b = el('button', 'sb', text);
    b.type = 'button';
    b.title = title;
    Object.keys(data).forEach(function (k) { b.dataset[k] = data[k]; });
    return b;
  }
  function renderPlans(plans, stale) {
    var sig = JSON.stringify(plans || []) + (stale ? 'x' : '');
    if (sig === planSig) { return; }
    planSig = sig;
    var box = $('dateList');
    box.textContent = '';
    box.hidden = !(plans && plans.length);
    if (!plans || !plans.length) { return; }
    box.appendChild(el('div', 'caption', stale ? 'Geplante Termine (Stand vom letzten Programmstart – Bearbeiten geht nur bei laufendem Programm)' : 'Geplante Termine'));
    plans.forEach(function (p) {
      var card = el('div', 'plancard');
      var head = el('div', 'planhead');
      head.appendChild(el('strong', '', p.label + (p.loaded ? ' · geladen' : '')));
      if (!stale) {
        var date = el('input');
        date.type = 'date';
        date.value = p.date;
        date.min = todayIso();
        date.title = 'Termin auf ein anderes Datum legen';
        date.dataset.planDate = p.date;
        head.appendChild(date);
        head.appendChild(smallBtn('×', 'Termin samt Dateien löschen', { plan: p.date }));
      }
      card.appendChild(head);
      var list = el('ol', 'planfiles');
      (p.files || []).forEach(function (name, i) {
        var li = el('li');
        li.appendChild(el('span', 'fn', name));
        if (!stale) {
          var tools = el('span', 'ft');
          tools.appendChild(smallBtn('‹', 'Eine Stelle nach vorn', { pf: p.date, i: String(i), dir: '-1' }));
          tools.appendChild(smallBtn('›', 'Eine Stelle nach hinten', { pf: p.date, i: String(i), dir: '1' }));
          tools.appendChild(smallBtn('×', 'Datei entfernen', { pfdel: p.date, i: String(i) }));
          li.appendChild(tools);
        }
        list.appendChild(li);
      });
      card.appendChild(list);
      box.appendChild(card);
    });
  }
  function mvButton(i, dir) {
    var b = el('button', 'mv ' + (dir < 0 ? 'back' : 'fwd'), dir < 0 ? '‹' : '›');
    b.type = 'button';
    b.title = dir < 0 ? 'Eine Stelle nach vorn' : 'Eine Stelle nach hinten';
    b.dataset.mv = String(i);
    b.dataset.dir = String(dir);
    return b;
  }
  function renderImages(s) {
    renderPlans(s.plans);
    var items = s.images.items;
    var keys = items.map(function (it) { return it.key; }).join(',');
    $('noImages').hidden = items.length > 0 || $('ablage').hidden;
    $('imgBadge').hidden = items.length === 0;
    $('imgBadge').textContent = String(items.length);
    $('clearBtn').disabled = items.length === 0;
    var g = s.gallery;
    $('galleryInfo').textContent = g ? ('Bild ' + (g.index + 1) + ' von ' + g.count + ' auf dem Beamer')
      : (items.length ? items.length + (items.length === 1 ? ' Bild' : ' Bilder') + ' abgelegt – antippen zeigt auf dem Beamer' : 'Keine Bilder');
    if (keys !== thumbKeys) {
      thumbKeys = keys;
      thumbUrls.forEach(function (u) { URL.revokeObjectURL(u); });
      thumbUrls = [];
      var box = $('thumbs');
      box.textContent = '';
      items.forEach(function (it, i) {
        var tile = el('button', 'thumb');
        tile.type = 'button';
        tile.title = it.name + ' – antippen zeigt auf dem Beamer, halten und ziehen ändert die Reihenfolge';
        tile.dataset.index = String(i);
        var img = el('img');
        img.alt = it.name;
        tile.appendChild(img);
        tile.appendChild(el('span', 'no', String(i + 1)));
        var del = el('button', 'del', '×');
        del.type = 'button';
        del.title = 'Dieses Bild entfernen';
        del.dataset.del = String(i);
        tile.appendChild(del);
        if (it.kind && it.kind !== 'image') {
          tile.appendChild(el('span', 'kind', it.kind === 'video' ? 'Video' : 'Musik'));
        }
        box.appendChild(tile);
        request('GET', '/api/thumb/' + i).then(function (blob) {
          var url = URL.createObjectURL(blob);
          thumbUrls.push(url);
          img.src = url;
        }).catch(function () {});
      });
    }
    var current = g ? g.index : -1;
    Array.prototype.forEach.call($('thumbs').children, function (tile, i) { tile.classList.toggle('on', i === current); });
  }

  function renderCameras(s) {
    var list = $('camList');
    var sig = JSON.stringify(s.cameras);
    if (list.dataset.sig !== sig) {
      list.dataset.sig = sig;
      list.textContent = '';
      s.cameras.forEach(function (cam, i) {
        var row = el('div', 'cam');
        var left = el('div');
        left.appendChild(el('div', 'name', cam.name));
        left.appendChild(el('div', 'muted', cam.live ? 'Bild läuft' : 'Keine Kamera'));
        row.appendChild(left);
        var btn = el('button', 'pill' + (cam.fullscreen ? ' on' : ''), cam.fullscreen ? 'Vollbild schließen' : 'Vollbild auf Beamer');
        btn.type = 'button';
        btn.disabled = !cam.live && !cam.fullscreen;
        btn.title = 'Kamerabild im Vollbild auf dem Beamer zeigen oder wieder schließen';
        btn.dataset.cam = String(i);
        row.appendChild(btn);
        list.appendChild(row);
      });
    }
    $('camCloseBtn').disabled = !s.cameras.some(function (c) { return c.fullscreen; });
    $('atemCard').hidden = !s.atem.enabled;
    renderMixer(s.mixer);
    if (s.atem.channels) {
      var names = { presentation: 'Präsentation', camera: 'Kamera', default: 'Standard' };
      Array.prototype.forEach.call(document.querySelectorAll('button[data-atem]'), function (b) {
        var no = s.atem.channels[b.dataset.atem];
        b.textContent = names[b.dataset.atem] + (no ? ' (Eingang ' + no + ')' : '');
      });
    }
  }

  /* ---------------- Mischpult (X AIR) ---------------- */
  var mixDrag = {};                       // Kanal -> Zeitpunkt, bis zu dem der Regler nicht überschrieben wird
  var mixMute = {};
  function faderDb(level) {
    if (level <= 0) { return '−∞'; }
    var db = level >= 0.5 ? level * 40 - 30 : level >= 0.25 ? level * 80 - 50 : level >= 0.0625 ? level * 160 - 70 : level * 480 - 90;
    return (db > 0 ? '+' : db < 0 ? '−' : '') + Math.abs(db).toFixed(1);
  }
  function renderMixer(mx) {
    var card = $('mixerCard');
    card.hidden = !mx;
    if (card.hidden) { return; }
    var chip = $('mixerState');
    var off = !mx.enabled;
    $('mixerOff').hidden = !off;
    $('mixerList').hidden = off;
    $('mixerMuteAll').hidden = off;
    chip.textContent = off ? 'aus' : mx.connected ? 'verbunden' : 'nicht erreichbar';
    if (off) { return; }
    var list = $('mixerList');
    var channels = mx.channels || [];
    if (list.children.length !== channels.length) {
      list.textContent = '';
      channels.forEach(function (ch) {
        var row = el('div', 'mixrow');
        row.dataset.ch = String(ch.n);
        var mute = el('button', 'pill', '');
        mute.type = 'button';
        mute.dataset.mute = String(ch.n);
        mute.title = 'Kanal stummschalten / wieder einschalten';
        var fader = el('input', '');
        fader.type = 'range'; fader.min = '0'; fader.max = '1'; fader.step = '0.005'; fader.value = '0';
        fader.dataset.fader = String(ch.n);
        fader.title = 'Lauter / leiser';
        fader.setAttribute('aria-label', 'Lautstärke Kanal ' + ch.n);
        var db = el('span', 'mixdb', '');
        var nm = el('span', 'mixname', '');
        row.appendChild(mute); row.appendChild(fader); row.appendChild(db); row.appendChild(nm);
        list.appendChild(row);
      });
    }
    channels.forEach(function (ch, i) {
      var row = list.children[i];
      var mute = row.children[0], fader = row.children[1], db = row.children[2];
      mixMute[ch.n] = !!ch.mute;
      mute.textContent = String(ch.n);
      mute.title = (ch.name ? ch.name + ' – ' : '') + 'Kanal stummschalten / wieder einschalten';
      row.children[3].textContent = ch.name || '';
      mute.classList.toggle('muted', !!ch.mute);
      if (ch.level !== null && ch.level !== undefined && !(mixDrag[ch.n] > Date.now())) {
        fader.value = String(ch.level);
        fader.style.setProperty('--p', (ch.level * 100) + '%');
        db.textContent = faderDb(ch.level);
      }
    });
  }
  function bindMixer() {
    var list = $('mixerList');
    list.addEventListener('input', function (e) {
      var f = e.target.closest('input[data-fader]');
      if (!f) { return; }
      mixDrag[f.dataset.fader] = Date.now() + 2500;
      f.style.setProperty('--p', (Number(f.value) * 100) + '%');
      f.parentNode.children[2].textContent = faderDb(Number(f.value));
    });
    list.addEventListener('change', function (e) {
      var f = e.target.closest('input[data-fader]');
      if (!f) { return; }
      mixDrag[f.dataset.fader] = Date.now() + 1500;
      actQuiet('mixer_level', { channel: Number(f.dataset.fader), level: Number(f.value) });
    });
    list.addEventListener('click', function (e) {
      var b = e.target.closest('button[data-mute]');
      if (!b) { return; }
      var n = Number(b.dataset.mute);
      var next = !mixMute[n];
      mixMute[n] = next;
      b.classList.toggle('muted', next);
      actQuiet('mixer_mute', { channel: n, mute: next });
    });
  }
  bindMixer();
  $('mixerMuteAll').addEventListener('click', function () {
    Array.prototype.forEach.call(document.querySelectorAll('#mixerList button[data-mute]'), function (b) {
      mixMute[Number(b.dataset.mute)] = true; b.classList.add('muted');
    });
    actQuiet('mixer_mute_all', {});
  });

  var pauseOpen = false;
  var maxLines = 11, maxTotal = 51, maxChars = 50, pauseFit = null;
  var MONO = 'ui-monospace, "SF Mono", Menlo, Consolas, "Courier New", monospace';
  var measureCtx = null;
  function fitFont(px) {
    return (pauseFit.italic ? 'italic ' : '') + (pauseFit.bold ? '700 ' : '400 ') + px + 'px "' + pauseFit.family + '", serif';
  }
  /* Ansagen-Feld wie im Programm: Mit Pausenfolie wird deren Schrift so skaliert, dass eine volle Zeile der Folie genau
     bis zum rechten Rand reicht; die Höhe reicht genau für alle erlaubten Zeilen. Ohne Folie: maxChars Zeichen breit. */
  function layoutLines() {
    var box = $('lines');
    if (box.hidden) { return; }
    var inner = box.clientWidth - 26;
    if (inner <= 0) { return; }
    measureCtx = measureCtx || document.createElement('canvas').getContext('2d');
    var lines = box.value.split('\n');
    var size, lineRatio, fontAt;
    if (pauseFit && pauseFit.width > 0) {
      size = pauseFit.px * inner / pauseFit.width;          // volle Zeile der Folie = volle Feldbreite (wie im Programm)
      lineRatio = pauseFit.line > 0 ? pauseFit.line / pauseFit.px : 1.25;
      fontAt = function (px) { return fitFont(px.toFixed(2)); };
    } else {
      size = inner / (Math.max(10, maxChars || 50) * 0.6);   // ohne Folie: maxChars Zeichen breit
      lineRatio = 1.5;
      fontAt = function (px) { return px.toFixed(2) + 'px ' + MONO; };
    }
    // Nie etwas verdecken: Ist eine Zeile breiter (z. B. noch nicht gekürzt), Schrift so weit verkleinern, dass sie passt
    measureCtx.font = fontAt(size);
    var widest = lines.reduce(function (w, l) { return Math.max(w, measureCtx.measureText(l).width); }, 0);
    if (widest > inner) { size = size * inner / widest; }
    box.style.font = fontAt(size);
    var lineH = Math.ceil(size * lineRatio);
    box.style.lineHeight = lineH + 'px';
    box.style.height = (Math.max(maxLines + 3, lines.length) * lineH + 16 + 2 + 8) + 'px';
    var extra = Math.max(0, lines.filter(function (l, i) { return i >= maxLines && l.trim() !== ''; }).length);
    var note = $('linesExtra');
    note.hidden = !extra;
    note.textContent = extra ? 'Ab Zeile ' + (maxLines + 1) + ' nur vorgemerkt – wird nicht angezeigt (' + extra + ' Zeile' + (extra === 1 ? '' : 'n') + ')' : '';
    markTooWide();
  }
  /* Zeile breiter als das Feld der Folie (gemessen mit derselben Schrift): roter Rand. Gekürzt wird beim Speichern
     im Programm – mit genau denselben Maßen wie dort. */
  function markTooWide() {
    var box = $('lines');
    var tooWide = false;
    if (pauseFit && pauseFit.chars) {
      tooWide = box.value.split('\n').some(function (l) { return lineWidth(l) > pauseFit.width + 0.01; });
    }
    box.classList.toggle('toowide', tooWide);
  }
  /* Breite einer Zeile in der Schrift der Folie – aus den Zeichenbreiten, die das Programm mitschickt (genau wie dort) */
  function lineWidth(l) {
    var w = 0;
    for (var i = 0; i < l.length; i++) {
      var c = pauseFit.chars[l[i]];
      w += c === undefined ? pauseFit.other : c;
    }
    return w;
  }
  function fits(text) {
    var lines = text.split('\n');
    if (lines.length > maxTotal) { return false; }
    if (pauseFit && pauseFit.chars) { return lines.every(function (l) { return lineWidth(l) <= pauseFit.width + 0.01; }); }
    if (maxChars > 0) { return lines.every(function (l) { return l.length <= maxChars; }); }
    return true;
  }
  /* Wie im Programm: Passt die Eingabe nicht mehr ins Feld der Folie (Zeilen oder Breite), wird sie zurückgenommen */
  var lastFit = '';
  function clampLines() {
    var box = $('lines');
    if (fits(box.value)) { lastFit = box.value; return; }
    var pos = box.selectionStart - (box.value.length - lastFit.length);
    box.value = fits(lastFit) ? lastFit : '';
    box.setSelectionRange(Math.max(0, pos), Math.max(0, pos));
    box.classList.add('full');
    setTimeout(function () { box.classList.remove('full'); }, 400);
  }
  /* ---------------- Vorgemerkte Lieder: Liste klappt aus der Suchleiste auf ---------------- */
  var planOpen = false, offlinePlanAt = 0, planSongsList = [], planTitlesSig = null, planTitlesSeq = 0, planHold = 0;
  function planSongs() { return planSongsList.slice(); }
  function setPlanOpen(open) {
    planOpen = open;
    $('planDrop').hidden = !open;
    $('planBtn').classList.toggle('on', open);
    $('planBtn').setAttribute('aria-expanded', open ? 'true' : 'false');
  }
  function renderPlan(p) {
    if (Date.now() < planHold) { return; }          // eigene Änderung ist unterwegs: nicht mit altem Stand überschreiben
    planSongsList = ((p && p.songs) || []).slice();
    drawPlan();
  }
  function drawPlan() {
    var songs = planSongsList;
    $('planCount').textContent = songs.length;
    $('planCount').hidden = songs.length === 0;
    $('planBtn').classList.toggle('has', songs.length > 0);
    $('planClear').hidden = songs.length === 0;
    $('planEmpty').hidden = songs.length > 0;
    loadPlanTitles(songs);
  }
  function drawPlanList(songs, titles) {
    var box = $('planList');
    box.textContent = '';
    songs.forEach(function (number, i) {
      var hit = titles ? titles[i] : null;
      var item = el('li', titles && !hit ? 'missing' : '');
      var pick = el('button', 'planpick');
      pick.type = 'button';
      pick.dataset.query = String(number);
      pick.appendChild(el('span', 'no', hit ? String(hit.nummer) : String(number)));
      pick.appendChild(el('span', 'ti', hit ? hit.titel : (titles ? 'nicht gefunden' : '')));
      item.appendChild(pick);
      item.appendChild(smallBtn('×', 'Aus der Liste nehmen', { planDel: String(i) }));
      box.appendChild(item);
    });
  }
  /* Titel zu den vorgemerkten Nummern (aus der Liederliste auf dem Server) */
  function loadPlanTitles(songs) {
    var sig = JSON.stringify(songs);
    if (sig === planTitlesSig) { return; }
    planTitlesSig = sig;
    var seq = ++planTitlesSeq;
    drawPlanList(songs, null);
    if (!songs.length) { return; }
    request('POST', '/api/plan_titles', { songs: songs }).then(function (r) {
      if (seq === planTitlesSeq) { drawPlanList(songs, r.index ? r.titles : null); }
    }).catch(function () { planTitlesSig = null; });
  }
  function loadOfflinePlans() {
    request('GET', '/api/plans_last').then(function (r) { renderPlans(r.plans || [], true); }).catch(function () {});
  }
  function loadOfflinePlan() {
    if (Date.now() - offlinePlanAt < 5000) { return; }
    offlinePlanAt = Date.now();
    request('GET', '/api/plan').then(function (r) { renderPlan(r.pending || r.last || { songs: [] }); }).catch(function () {});
  }
  function sendPlan() {
    planHold = Date.now() + 4000;
    return act('plan_set', { songs: planSongs() }, true).then(function (r) {
      if (r && r.queued) { offlinePlanAt = 0; toast('Vorgemerkt – wird beim nächsten Start übernommen'); }
    }).catch(function (err) { toast(err.message, true); });
  }
  /* Treffer der Suche vormerken (das „+“ in der Trefferliste) */
  function planAdd(nummer, keepResults) {
    if (!nummer) { return; }
    var key = String(nummer).toLowerCase();
    if (planSongsList.some(function (n) { return String(n).toLowerCase() === key; })) { toast('Nr. ' + nummer + ' ist schon vorgemerkt'); return; }
    planSongsList.push(String(nummer));
    drawPlan();
    if (!keepResults) { hideResults(); $('q').value = ''; }
    sendPlan().then(function () { toast('Nr. ' + nummer + ' vorgemerkt'); });
  }
  on('planBtn', 'click', function () { setPlanOpen(!planOpen); });
  on('planClear', 'click', function () { planSongsList = []; drawPlan(); sendPlan(); });
  on('planList', 'click', function (e) {
    var del = e.target.closest('button[data-plan-del]');
    if (del) {
      planSongsList.splice(Number(del.dataset.planDel), 1);
      drawPlan();
      sendPlan();
      return;
    }
    var pick = e.target.closest('button.planpick');
    if (!pick) { return; }
    if (document.body.classList.contains('offline')) { $('q').value = pick.dataset.query; $('q').dispatchEvent(new Event('input')); setPlanOpen(false); return; }
    request('POST', '/api/search', { text: pick.dataset.query }).then(function (data) {
      var song = data.songs && data.songs[0];
      if (!song) { toast('Lied nicht gefunden', true); return; }
      setPlanOpen(false);
      return act('select', { rowid: Number(song.rowid) });
    }).catch(function (err) { if (err && err.message !== 'Bitte anmelden.') { toast(err.message, true); } });
  });

  function setPauseOpen(open) {
    pauseOpen = open;
    $('lines').hidden = !open;
    $('pauseChevron').classList.toggle('open', open);
    if (open) { layoutLines(); }
  }
  function renderPause(p) {
    $('pauseBtn').classList.toggle('running', p.running);
    $('pauseBtn').title = p.running ? 'Pausentimer beenden' : 'Pausentimer starten';
    var title = $('pauseTitle');
    title.textContent = p.running && p.seconds_left !== null ? 'noch ' + mmss(p.seconds_left) : 'Pausentimer';
    title.classList.toggle('run', p.running);
    maxLines = p.max_lines;
    maxTotal = p.max_total || p.max_lines;
    maxChars = p.max_chars;
    pauseFit = p.fit || null;
    $('pauseOffline').hidden = true;
    $('lines').title = 'Ansagen für die Pausenfolie – eine Zeile pro Ansage (' + p.max_lines + ' Zeilen werden angezeigt, weitere nur vorgemerkt' +
      (p.max_chars > 0 ? ' mit je ' + p.max_chars + ' Zeichen' : '; zu lange Zeilen werden passend gekürzt') + ')';
    if (document.activeElement !== $('lines') && !$('lines').dataset.dirty) { $('lines').value = p.lines.join('\n'); lastFit = $('lines').value; }
    if (document.activeElement !== $('endTime') && !$('endTime').dataset.dirty) { $('endTime').value = p.end; }
    layoutLines();
  }

  /* ---------------- Suche ---------------- */
  function showResults() {
    $('results').hidden = false;
    $('tab-song').classList.add('searching');
  }
  function hideResults() {
    $('results').hidden = true;
    $('results').textContent = '';
    $('tab-song').classList.remove('searching');
  }
  function search() {
    var text = $('q').value.trim();
    var list = $('results');
    if (!text) { hideResults(); return; }
    var seq = ++searchSeq;
    request('POST', '/api/search', { text: text }).then(function (data) {
      if (seq !== searchSeq) { return; }
      list.textContent = '';
      showResults();
      if (data.offline && data.songs.length) { list.appendChild(el('li', 'muted', 'Programm aus – antippen merkt das Lied vor')); }
      else if (data.songs.length) { list.appendChild(el('li', 'muted', 'Antippen wählt das Lied · + merkt es vor')); }
      if (!data.songs.length) {
        var none = el('li', 'muted', 'Kein Lied gefunden');
        list.appendChild(none);
        return;
      }
      data.songs.forEach(function (song) {
        var item = el('li');
        var btn = el('button');
        btn.appendChild(el('span', 'no', String(song.nummer)));
        btn.appendChild(document.createTextNode(song.titel || ''));
        btn.type = 'button';
        btn.dataset.rowid = String(song.rowid);
        btn.dataset.nummer = String(song.nummer);
        item.appendChild(btn);
        var add = el('button', 'add', '+');
        add.type = 'button';
        add.title = 'Vormerken (kommt zu den vorgemerkten Liedern)';
        add.setAttribute('aria-label', 'Nr. ' + song.nummer + ' vormerken');
        add.dataset.plan = String(song.nummer);
        item.appendChild(add);
        list.appendChild(item);
      });
      if (data.more) { list.appendChild(el('li', 'muted', 'Weitere Treffer – bitte genauer suchen')); }
    }).catch(function (err) { if (err.message !== 'Bitte anmelden.') { toast(err.message, true); } });
  }

  /* ---------------- Bedienung ---------------- */
  function on(id, type, handler) { $(id).addEventListener(type, handler); }

  on('loginBtn', 'click', login);
  on('pin', 'keydown', function (e) { if (e.key === 'Enter') { login(); } });
  on('logoutBtn', 'click', showLogin);
  on('escBtn', 'click', function () { actQuiet('escape'); });

  function showTab() { layoutLines(); }          // es gibt nur noch eine Seite; die Bereiche klappen auf und zu
  on('songTitle', 'click', function () {
    if (!state || !state.song) { return; }
    $('q').value = String(state.song.nummer);
    $('q').focus();
    $('q').select();
  });
  on('q', 'focus', function () { showTab('song'); });

  on('q', 'input', function () { clearTimeout(searchTimer); searchTimer = setTimeout(search, 250); });
  on('q', 'keydown', function (e) { if (e.key === 'Enter') { clearTimeout(searchTimer); search(); } });
  on('results', 'click', function (e) {
    var plus = e.target.closest('button[data-plan]');
    if (plus) { planAdd(plus.dataset.plan, true); return; }
    var btn = e.target.closest('button[data-rowid]');
    if (!btn) { return; }
    if (document.body.classList.contains('offline')) { planAdd(btn.dataset.nummer); return; }
    act('select', { rowid: Number(btn.dataset.rowid) }).then(function () {
      hideResults();
      $('q').value = '';
    }).catch(function () {});
  });
  on('gongBtn', 'click', function () { actQuiet('gong'); });
  on('showBtn', 'click', function () { actQuiet('show_song'); });
  on('closeBeamerBtn', 'click', function () { actQuiet('beamer_close'); });
  on('a1', 'click', function () { actQuiet('audio_play', { slot: 0 }); });
  on('a2', 'click', function () { actQuiet('audio_play', { slot: 1 }); });
  on('playBtn', 'click', function () { actQuiet('audio_toggle'); });
  on('stopBtn', 'click', function () { actQuiet('audio_stop'); });
  on('seek', 'pointerdown', function () { seeking = true; });
  on('seek', 'input', function () { $('seek').style.setProperty('--p', $('seek').value + '%'); });
  on('seek', 'change', function () {
    seeking = false;
    actQuiet('audio_seek', { percent: Number($('seek').value) });
  });

  on('recBtn', 'click', function () { actQuiet('record_toggle'); });
  on('saveBtn', 'click', function () {
    act('record_save', { preacher: $('preacher').value }).then(function () {
      $('preacher').value = '';
      toast('Aufnahme gespeichert');
    }).catch(function () {});
  });

  on('thumbs', 'click', function (e) {
    var del = e.target.closest('button[data-del]');
    if (del) {
      e.stopPropagation();
      if (window.confirm('Dieses Bild entfernen?')) { actQuiet('images_remove', { index: Number(del.dataset.del) }); }
      return;
    }
    if (dragJustEnded) { return; }
    var tile = e.target.closest('.thumb');
    if (tile) { actQuiet('images_open', { index: Number(tile.dataset.index) }); }
  });
  /* Ablage (Hinzufügen, Termine, Vorgemerkte) unter den Bildern ein-/ausklappen */
  function setAblage(open) {
    $('ablage').hidden = !open;
    $('ablageToggle').classList.toggle('open', open);
    $('ablageToggle').setAttribute('aria-expanded', open ? 'true' : 'false');
    $('noImages').hidden = $('thumbs').children.length > 0 || !open;
    try { localStorage.setItem('lm-ablage', open ? 'open' : 'closed'); } catch (e) {}
  }
  on('ablageToggle', 'click', function () { setAblage($('ablage').hidden); });
  on('galleryInfo', 'click', function () { setAblage($('ablage').hidden); });
  try { setAblage(localStorage.getItem('lm-ablage') === 'open'); } catch (e) { setAblage(false); }

  /* Textgröße */
  var baseFs = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--fs')) || 16;
  var baseFsSmall = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--fs-small')) || 14;
  function setTextSize(factor) {
    document.documentElement.style.setProperty('--fs', (baseFs * factor) + 'px');
    document.documentElement.style.setProperty('--fs-small', (baseFsSmall * factor) + 'px');
    Array.prototype.forEach.call(document.querySelectorAll('#sizeSeg button'), function (b) {
      b.classList.toggle('on', Number(b.dataset.size) === factor);
    });
    try { localStorage.setItem('lm-size', String(factor)); } catch (e) {}
  }
  on('sizeSeg', 'click', function (e) {
    var b = e.target.closest('button[data-size]');
    if (b) { setTextSize(Number(b.dataset.size)); }
  });
  try { setTextSize(Number(localStorage.getItem('lm-size')) || 1); } catch (e) { setTextSize(1); }
  on('foldResetBtn', 'click', function () {
    try {
      Object.keys(localStorage).forEach(function (k) { if (k.indexOf('lm-fold-') === 0 || k === 'lm-ablage') { localStorage.removeItem(k); } });
    } catch (e) {}
    Array.prototype.forEach.call(document.querySelectorAll('details[data-fold]'), function (d) { d.open = false; });
    setAblage(false);
    toast('Ansicht zurückgesetzt');
  });

  /* Bilder ziehen: Finger kurz halten, dann ziehen (Maus: einfach ziehen) – ändert die Reihenfolge */
  var dragState = null, dragJustEnded = false;
  function thumbUnder(x, y, except) {
    var hit = null;
    Array.prototype.forEach.call($('thumbs').children, function (t) {
      if (t === except) { return; }
      var r = t.getBoundingClientRect();
      if (x >= r.left && x <= r.right && y >= r.top && y <= r.bottom) { hit = t; }
    });
    return hit;
  }
  function endDrag(apply) {
    if (!dragState) { return; }
    clearTimeout(dragState.timer);
    var d = dragState;
    dragState = null;
    d.tile.classList.remove('dragging');
    d.tile.style.transform = '';
    Array.prototype.forEach.call($('thumbs').children, function (t) { t.classList.remove('over'); });
    if (d.active) {
      dragJustEnded = true;
      setTimeout(function () { dragJustEnded = false; }, 350);
      if (apply && d.over !== d.from) { actQuiet('images_move', { index: d.from, to: d.over }); }
    }
  }
  $('thumbs').addEventListener('pointerdown', function (e) {
    var tile = e.target.closest('.thumb');
    if (!tile || e.target.closest('button[data-del]') || (e.pointerType === 'mouse' && e.button !== 0)) { return; }
    var from = Number(tile.dataset.index);
    dragState = { tile: tile, from: from, over: from, x: e.clientX, y: e.clientY, active: false, pid: e.pointerId, touch: e.pointerType !== 'mouse' };
    dragState.timer = setTimeout(function () {
      if (!dragState) { return; }
      dragState.active = true;
      tile.classList.add('dragging');
      if (navigator.vibrate) { navigator.vibrate(12); }
    }, dragState.touch ? 380 : 0);
  });
  $('thumbs').addEventListener('pointermove', function (e) {
    var d = dragState;
    if (!d) { return; }
    if (!d.active) {
      if (Math.abs(e.clientX - d.x) + Math.abs(e.clientY - d.y) > 10) { if (d.touch) { endDrag(false); } else { d.active = true; d.tile.classList.add('dragging'); } }
      return;
    }
    d.tile.style.transform = 'translate(' + (e.clientX - d.x) + 'px,' + (e.clientY - d.y) + 'px)';
    var over = thumbUnder(e.clientX, e.clientY, d.tile);
    Array.prototype.forEach.call($('thumbs').children, function (t) { t.classList.toggle('over', t === over); });
    d.over = over ? Number(over.dataset.index) : d.from;
  });
  $('thumbs').addEventListener('touchmove', function (e) { if (dragState && dragState.active) { e.preventDefault(); } }, { passive: false });
  $('thumbs').addEventListener('contextmenu', function (e) { e.preventDefault(); });
  ['pointerup', 'pointercancel', 'pointerleave'].forEach(function (type) {
    $('thumbs').addEventListener(type, function () { endDrag(type === 'pointerup'); });
  });
  on('dateList', 'click', function (e) {
    var b = e.target.closest('button');
    if (!b) { return; }
    if (b.dataset.plan) {
      if (window.confirm('Diesen Termin samt Dateien löschen?')) { actQuiet('plans_remove', { date: b.dataset.plan }); }
    } else if (b.dataset.pf) {
      actQuiet('plans_move_file', { date: b.dataset.pf, index: Number(b.dataset.i), dir: Number(b.dataset.dir) });
    } else if (b.dataset.pfdel) {
      if (window.confirm('Diese Datei aus dem Termin entfernen?')) { actQuiet('plans_remove_file', { date: b.dataset.pfdel, index: Number(b.dataset.i) }); }
    }
  });
  on('dateList', 'change', function (e) {
    var d = e.target.closest('input[data-plan-date]');
    if (d && d.value) { actQuiet('plans_date', { date: d.dataset.planDate, to: d.value }); }
  });
  on('clearBtn', 'click', function () {
    if (window.confirm('Alle abgelegten Bilder entfernen?')) { actQuiet('images_clear'); }
  });
  on('queueClearBtn', 'click', function () {
    if (window.confirm('Vorgemerkte Bilder auf dem Server verwerfen?')) {
      request('POST', '/api/inbox_clear', {}).then(function () { showQueue(0); renderQueue([]); })
        .catch(function (err) { toast(err.message, true); });
    }
  });
  /* Bild groß auf dem Handy ansehen (vorgemerkte Bilder, solange das Programm aus ist) */
  function openViewer(src) {
    if (!src) { return; }
    $('viewer').querySelector('img').src = src;
    $('viewer').hidden = false;
  }
  function closeViewer() { $('viewer').hidden = true; $('viewer').querySelector('img').removeAttribute('src'); }
  on('viewer', 'click', closeViewer);
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !$('viewer').hidden) { closeViewer(); } });
  on('songThumbs', 'click', function (e) {
    var thumb = e.target.closest('.thumb');
    if (thumb) { openViewer(thumb.querySelector('img').src); }
  });
  on('queueThumbs', 'click', function (e) {
    var mv = e.target.closest('button[data-qmv]');
    if (mv) {
      request('POST', '/api/inbox_move', { id: Number(mv.dataset.qmv), dir: Number(mv.dataset.dir) }).then(function () { refreshQueue(); })
        .catch(function (err) { toast(err.message, true); });
      return;
    }
    var del = e.target.closest('button[data-qdel]');
    if (!del) {
      var thumb = e.target.closest('.thumb');
      var shown = thumb && thumb.querySelector('img');
      if (shown && shown.src) { openViewer(shown.src); }
      return;
    }
    request('POST', '/api/inbox_remove', { id: Number(del.dataset.qdel) }).then(function () { refreshQueue(); })
      .catch(function (err) { toast(err.message, true); });
  });
  on('queueThumbs', 'change', function (e) {
    var d = e.target.closest('input[data-qdate]');
    if (!d) { return; }
    request('POST', '/api/inbox_date', { from: d.dataset.qdate, to: d.value }).then(function () { refreshQueue(); })
      .catch(function (err) { toast(err.message, true); });
  });
  on('upload', 'change', function () {
    var files = Array.prototype.slice.call($('upload').files);
    $('upload').value = '';
    var done = 0, failed = 0, queued = 0, planned = 0;
    files.reduce(function (chain, file) {
      return chain.then(function () {
        var when = $('uploadDate').value;
        var name = (when ? '@' + when + '@' : '') + file.name;
        return request('POST', '/api/upload?name=' + encodeURIComponent(name), undefined, file).then(function (r) {
          if (r.queued) { queued += 1; refreshQueue(); }
          planned += r.planned || 0;
          done += r.added || 0;
          failed += r.failed || 0;
        }).catch(function (err) { failed += 1; toast(err.message, true); });
      });
    }, Promise.resolve()).then(function () {
      if (queued) { toast(queued + (queued === 1 ? ' Bild' : ' Bilder') + ' vorgemerkt – kommen beim nächsten Programmstart'); }
      if (planned) { toast(planned + (planned === 1 ? ' Datei' : ' Dateien') + ' für den Termin vorgemerkt'); }
      if (done) { toast(done + (done === 1 ? ' Bild' : ' Bilder') + ' hinzugefügt'); }
      refresh();
    });
  });

  on('camList', 'click', function (e) {
    var btn = e.target.closest('button[data-cam]');
    if (btn) { actQuiet('camera_fullscreen', { index: Number(btn.dataset.cam) }); }
  });
  on('camCloseBtn', 'click', function () { actQuiet('camera_close'); });
  on('atemCard', 'click', function (e) {
    var btn = e.target.closest('button[data-atem]');
    if (btn) { act('atem', { kind: btn.dataset.atem }).then(function () { toast('ATEM umgeschaltet'); }).catch(function () {}); }
  });

  function sendPauseSettings() {
    var args = { lines: $('lines').value.split('\n') };
    if (!document.body.classList.contains('offline')) { args.end = $('endTime').value; }   // Endzeit nur bei laufendem Programm
    return act('pause_set', args, true).then(function (r) {
      if (r && r.shortened) { toast('Zu lang für die Pausenfolie – passend gekürzt', true); }
      if (r && r.queued) { offlinePauseAt = 0; toast('Vorgemerkt – wird beim nächsten Start übernommen'); }
      delete $('lines').dataset.dirty;
      delete $('endTime').dataset.dirty;
    });
  }
  on('lines', 'input', function () { clampLines(); layoutLines(); $('lines').dataset.dirty = '1'; });
  on('endTime', 'input', function () { $('endTime').dataset.dirty = '1'; });
  on('lines', 'change', function () { sendPauseSettings().catch(function (err) { toast(err.message, true); }); });
  on('endTime', 'change', function () { sendPauseSettings().catch(function (err) { toast(err.message, true); }); });
  on('pauseTitle', 'click', function () { setPauseOpen(!pauseOpen); });
  on('pauseChevron', 'click', function () { setPauseOpen(!pauseOpen); });
  on('pauseBtn', 'click', function () {
    sendPauseSettings().then(function () { return act('pause_toggle'); }).catch(function (err) { toast(err.message, true); });
  });
  on('syncBtn', 'click', function () { actQuiet('sync_now'); });

  // Mit zwei Fingern zoomen ist erlaubt; Doppeltippen zoomt nicht (touch-action: manipulation), damit schnelles
  // Tippen auf Knöpfe nicht versehentlich vergrößert.
  window.addEventListener('resize', layoutLines);

  /* Bereiche ein-/ausklappen; der Zustand wird auf diesem Gerät gemerkt */
  Array.prototype.forEach.call(document.querySelectorAll('details[data-fold]'), function (d) {
    try {
      var saved = localStorage.getItem('lm-fold-' + d.dataset.fold);
      if (saved === 'open') { d.open = true; } else if (saved === 'closed') { d.open = false; }
    } catch (e) {}
    d.addEventListener('toggle', function () {
      try { localStorage.setItem('lm-fold-' + d.dataset.fold, d.open ? 'open' : 'closed'); } catch (e) {}
    });
  });
  if (token) { showApp(); } else { showLogin(); }
})();
"""


LOGIN_HINT = "die im Programm unter Einstellungen → Daten steht"
LOGIN_HINT_HOSTED = "die du in der Datei remote.php festgelegt hast"


def build_assets(values: dict) -> dict:
    """Pfad -> (Inhaltstyp, Bytes) für ``server/remote.php``. ``values`` enthält die Einträge aus ``REQUIRED_VALUES``.

    Anfragen gehen an das Skript selbst, dessen Name als ``__SELF__`` stehen bleibt (remote.php setzt ihn beim
    Ausliefern ein).
    """
    missing = [name for name in REQUIRED_VALUES if name not in values]
    if missing:
        raise KeyError(f"Design-Werte fehlen: {', '.join(missing)}")

    def fill(template: str) -> str:
        for name, svg in ICONS.items():
            template = template.replace(f"__ICON_{name}__", svg)
        for name in REQUIRED_VALUES:
            template = template.replace(f"__{name}__", str(values[name]))
        return template

    html, css, js = fill(HTML), fill(CSS), JS.replace("__RELAY__", "__SELF__")
    for old, new in (('href="/app.css"', 'href="__SELF__?asset=css"'), ('src="/app.js"', 'src="__SELF__?asset=js"'),
                     ('href="/favicon-32.png"', 'href="__SELF__?asset=favicon"'),
                     ('href="/icon-180.png"', 'href="__SELF__?asset=icon180"'),
                     ('href="/manifest.webmanifest"', 'href="__SELF__?asset=manifest"'),
                     (LOGIN_HINT, LOGIN_HINT_HOSTED)):
        if old not in html:
            raise ValueError(f"Die Webseite hat sich geändert, ‚{old}‘ fehlt: build_assets anpassen.")
        html = html.replace(old, new)
    # Logo für Lesezeichen, Browser-Tab und „Zum Home-Bildschirm“ (iPhone/Android); erzeugt aus ui/assets/logo.png
    from paths import ASSETS_DIR
    icons = {name: (ASSETS_DIR / "web" / name).read_bytes()
             for name in ("favicon-32.png", "icon-180.png", "icon-192.png", "icon-512.png")}
    manifest = json.dumps({
        "name": "LiedManager – Fernsteuerung", "short_name": "LiedManager", "lang": "de",
        "start_url": "__SELF__", "scope": "./", "display": "standalone",
        "background_color": values["CARD_BG"], "theme_color": values["CARD_BG"],
        "icons": [{"src": "__SELF__?asset=icon192", "sizes": "192x192", "type": "image/png"},
                  {"src": "__SELF__?asset=icon512", "sizes": "512x512", "type": "image/png"}],
    }, ensure_ascii=False, indent=1)
    return {
        "/": ("text/html; charset=utf-8", html.encode("utf-8")),
        "/app.css": ("text/css; charset=utf-8", css.encode("utf-8")),
        "/app.js": ("application/javascript; charset=utf-8", js.encode("utf-8")),
        "/manifest.webmanifest": ("application/manifest+json", manifest.encode("utf-8")),
        **{f"/{name}": ("image/png", data) for name, data in icons.items()},
    }
