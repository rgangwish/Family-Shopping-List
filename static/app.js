let items=[], cache={results:{}}, meta={}, rec={plan:{selected:[],shown:[]},recipes:[]}, openId=null, openRec=new Set();
const $=s=>document.querySelector(s);
const eur=v=>v==null?'':Number(v).toLocaleString('de-DE',{style:'currency',currency:'EUR'});
const usd=v=>v==null?'':'$'+Number(v).toFixed(2);
function esc(s){return String(s??'').replace(/[&<>"'`=]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;','`':'&#96;','=':'&#61;'}[c]));}
function toast(m){const e=$('#toast');e.textContent=m;e.classList.add('on');clearTimeout(e._t);e._t=setTimeout(()=>e.classList.remove('on'),2600);}

/* ---------- i18n ---------- */
const I18N={
 de:{title:'Einkaufsliste',tabList:'Liste',tabPlan:'Plan',tabRec:'Rezepte',addLocal:'Artikel hinzufügen …',addUS:'US-Artikel hinzufügen …',filter:'Suchen …',addTitle:'Neuer Artikel',addBtn:'Hinzufügen',deleted:'gelöscht',undo:'Rückgängig',swipeHint:'Antippen = Details · nach rechts wischen = kaufen · nach links = löschen',paidQ:'Kassenbon-Summe (€)? Leer lassen = überspringen',paid:'bezahlt',planned:'geplant',staple:'Vorrat (Grundnahrungsmittel)',staplesTitle:'Vorrat leer?',stapleHint:'Antippen setzt den Artikel auf die Liste',shareList:'Liste teilen',aisleHint:'Reihenfolge wie beim letzten Einkauf',devices:'Angemeldete Geräte',devThis:'dieses Gerät',devLegacy:'Alte Anmeldung (vor v40) – ein gemeinsamer Schlüssel',devRename:'Umbenennen',devRevoke:'Abmelden',devAll:'Alle anderen Geräte abmelden',devAllQ:'Alle anderen Geräte abmelden? Sie müssen die PIN neu eingeben.',devNameQ:'Name für dieses Gerät (z. B. „Omas Handy“)',devSeen:'zuletzt',stale:'Angebote sind {d} Tage alt – wöchentliche Aktualisierung hat nicht geklappt (Einstellungen › Status).',dealSwipeHint:'Nach rechts wischen = oben anpinnen · nach links = ausblenden',dealHidden:'Anzeige ausgeblendet',dealPinned:'Angepinnt',dealUnpinned:'Pin entfernt',dealShowHidden:'{n} ausgeblendet – zurückholen',dealPin:'Anpinnen',dealHide:'Ausblenden',noMatch:'Kein Treffer',us:'Commissary (US)',
  noneChecked:'Nichts angehakt – hake in der Liste an, was du diese Woche brauchst.',noSearch:'Noch keine Angebote geladen – oben rechts aktualisieren.',
  apply:'Übernehmen',home:'Zuhause',zipHint:'Zuhause = deine PLZ (mehrere mit Komma, z. B. Dorf + Einkaufsstadt). Auf Reisen einfach eine andere PLZ eintragen – Filialen und Entfernungen werden dann automatisch für den neuen Ort ermittelt.',setHome:'Als Zuhause festlegen',homeIs:'Zuhause',setupTitle:'Willkommen! Bitte zuerst deine Postleitzahl eintragen.',firstRunHint:'Danach sucht die App Angebote, Filialen und Entfernungen rund um diesen Ort (OpenStreetMap, kann 1–2 Minuten dauern).',expertBranch:'expert-Filiale (Kürzel aus der URL, z. B. wittlich)',about:'Über diese App',donate:'Unterstützen ♥',aboutText:'Private, selbst gehostete Einkaufsliste. Inoffizielle Quellen: Angebote von marktguru und einzelnen Händlerseiten, Karten/Adressen © OpenStreetMap-Mitwirkende (Nominatim/OSRM), Barcodes von Open Food Facts (ODbL), Spritpreise clever-tanken.de. Keine Gewähr für Preise – immer das Regal zählt.',zipBad:'Bitte eine 5-stellige PLZ eingeben.',
  rbNew:'Eigenes Rezept',rbEdit:'Rezept bearbeiten',rbName:'Titel',rbTime:'Minuten',rbIng:'Zutaten – eine pro Zeile, mit Menge',rbSteps:'Zubereitung',rbTags:'Schlagworte (Komma)',rbPhoto:'Foto',rbPhotoHint:'wird verkleinert gespeichert',rbSaved:'Rezept gespeichert',rbEditBtn:'Bearbeiten',rbOwn:'Eigenes',cancel:'Abbrechen',storesTitle:'Läden',storesHint:'Antippen = an/aus. Grün = aktiv, Zahl = Angebote diese Woche. Ausgeschaltete Läden verschwinden aus Angeboten, Plan und Rezepten.',storesNone:'Noch keine Angebote geladen.',storesOff:'aus',noOffersWeek:'diese Woche keine Angebote',hOffers:'Angebote (marktguru)',hDiesel:'Spritpreis (clever-tanken)',hBarcode:'Produktdatenbank (Open Food Facts)',hGeo:'Karten (OpenStreetMap)',hImport:'Rezept-Import',hBackup:'Nächtliches Backup',dupesTitle:'Doppelte Artikel?',merge:'Zusammenführen',usuallyAt:'meist bei',usuallyHere:'meist hier gekauft',readd:'Wieder drauf?',every:'etwa alle',days:'Tage',lowest:'Tiefstpreis seit',weeks:'Wochen',usually:'sonst',leftoverQ:'Das hast du kürzlich erst gekauft – vielleicht noch da?',boughtAgo:'vor',leftoverAct:'OK = diese Artikel von der Liste nehmen, Abbrechen = behalten',voice:'Per Sprache hinzufügen',voiceHint:'🎙 Tippen und sprechen: „Milch, Butter und 2 Paprika“',listening:'🎙 Ich höre …',voiceErr:'Spracheingabe nicht möglich:',share:'Liste teilen',copied:'In die Zwischenablage kopiert',backup:'Backup (.zip)',profPin:'Profil-PIN',famTag:'Familie',recEmpty:'Noch keine Vorschläge für diese Woche – oben auf „Rezepte vorschlagen“ tippen. Die Auswahl richtet sich nach den aktuellen Angeboten.',famPinLbl:'Familien-PIN',famAdd:'Mitglied hinzufügen',famMemberQ:'Name des Familienmitglieds:',famJoin:'Andere Familie freischalten (PIN)',famPinQ:'Familien-PIN:',famJoined:'Familie freigeschaltet',famNone:'Keine Familie freigeschaltet – bitte Familien-PIN eingeben oder neue Familie anlegen.',famPinSet:'Familien-PIN (schützt alle Mitglieder; leer = entfernen):',famDelQ:'Familie „{n}“ mit allen Mitgliedern, Listen, Rezepten und Historie endgültig löschen?',profPinQ:'PIN für Profil „{n}“:',profPinSet:'Neue PIN für dieses Profil (leer = PIN entfernen):',profPinOn:'🔒 Profil-PIN gesetzt',profPinOff:'Profil-PIN entfernt',profLocked:'Profil gesperrt',profiles:'Profile',profName:'Name',profZip:'PLZ',profEmoji:'Symbol',profCreate:'Neue Familie anlegen',profHint:'Jede Familie hat ein Hauptprofil (verwaltet Mitglieder und Familien-PIN) und beliebige Mitglieder mit eigener Liste. Andere Familien sind unsichtbar, bis ihre PIN auf diesem Gerät eingegeben wurde.',onList:'auf der Liste',profDelQ:'Profil „{n}“ mit Liste, Rezepten und Historie endgültig löschen?',scan:'Scannen',scanTitle:'Barcode scannen',scanHint:'Strichcode in den Rahmen halten …',noCam:'Keine Kamera verfügbar – Code unten eintippen.',noScanner:'Scanner konnte nicht geladen werden – Code unten eintippen.',scanUnknown:'nicht in der Produktdatenbank',scanUseCode:'Trotzdem übernehmen',scanUse:'Übernehmen',scanAgain:'Nochmal',hideRec:'Rezept ausblenden',hideQ:'Dieses Rezept für dieses Profil ausblenden?',hidden:'Ausgeblendet',hiddenN:'ausgeblendet',unhide:'alle wieder einblenden',fuelType:'Kraftstoff',uiSize:'Schriftgröße',sizeS:'Klein',sizeM:'Mittel',sizeL:'Groß',shopStart:'Einkaufen starten',tabDeals:'Angebote',dealsSearch:'Angebote durchsuchen …',allStores:'Alle Läden',dealsN:'{n} Angebote',dealsFrom:'ab',dealsUntil:'bis',dealsMore:'Mehr laden',dealsEmpty:'Keine Angebote gefunden.',dealsResetF:'Filter zurücksetzen',dealsBuilding:'Angebote werden geladen – beim ersten Mal dauert das 1–5 Minuten …',dealsAdded:'auf die Liste gesetzt',radius:'Umkreis',radiusHint:'Weitere Postleitzahlen mit zusätzlichen Läden',radiusNone:'Nur die eigene PLZ.',radiusBuilding:'Suche Läden im Umkreis … (einmalig, einige Minuten)',radiusFound:'{n} zusätzliche Läden über {z} PLZ:',radiusStores:'Läden',dealsUpdated:'Stand',toList:'Auf die Liste',srcTitle:'Weitere Quellen (nicht auf marktguru)',extraZips:'Zusätzliche PLZ',extraZipsHint:'Feste Extra-Postleitzahlen, z. B. die nächste Kreisstadt (Woolworth, KiK …)',extraZipsNone:'Keine. Mehrere mit Komma trennen (max. 4).',route:'Route planen',goingTo:'Ich fahre zu',autoPlan:'Automatisch',yourPick:'Deine Auswahl',bestAuto:'Günstigster Plan wäre',closedToday:'heute geschlossen',closesAt:'bis',opensAt:'ab',sortStore:'Nach Laden',sortAZ:'A–Z',noOfferGrp:'Ohne Angebot',notInPlan:'nicht im Plan',closedNow:'jetzt geschlossen',when:'Wann',modeNow:'Jetzt einkaufen',modeAhead:'Vorausplanen',modeNowHint:'Geschlossene Läden und solche, die vor Ankunft schließen, werden ausgelassen.',modeAheadHint:'Alle Läden werden eingeplant – Öffnungszeiten nur als Hinweis.',chosenN:'gewählt',active:'Aktiv',savedShort:'gespart',rename:'Umbenennen',delete:'Löschen',noHoursYet:'Öffnungszeiten erscheinen nach der ersten Route',closedSoonNote:'Heute nicht mehr eingeplant (zu / schließt vor Ankunft) – zum Erzwingen oben antippen',routeTitle:'Fahrtroute',routeBuilding:'Filialen werden geortet (einmalig, ca. 20 s) …',routeNone:'Keine Filiale geortet – unter Reise „Neu berechnen“ versuchen.',routeHome:'Zuhause',routeBack:'zurück',routeOpen:'In Google Maps öffnen',routeApple:'Apple Karten (1. Halt)',routeUnknown:'nicht geortet',routeNote:'Kürzeste Rundfahrt über die gewählten Filialen (Straßenkilometer von OpenStreetMap). Google Maps übernimmt alle Halte in dieser Reihenfolge.',shopping:'Einkauf',otherStore:'Sonstiges / anderer Laden',inCart:'Im Wagen',finishTrip:'Einkauf abschließen',resumeTrip:'Angefangenen Einkauf fortsetzen?',abortTrip:'Nichts abgehakt – Einkauf verwerfen?',finishQ:'{n} Artikel gekauft. Gekaufte Artikel von der Liste nehmen? (Abbrechen = Liste behalten, Einkauf trotzdem speichern)',tripSaved:'Einkauf gespeichert',spending:'Ausgaben',thisMonth:'diesen Monat',fuelShort:'Sprit',histNote:'Summen pro Monat (Waren + Sprit) aus abgeschlossenen Einkäufen. Letzte Einkäufe:',delTrip:'Diesen Einkauf aus der Historie löschen?',warming:'Angebote für Rezepte werden im Hintergrund aktualisiert …',installTitle:'Als App installieren',setupHint:'Weiteres Handy einrichten? Einrichtungsseite mit QR-Code:',installBtn:'Zum Startbildschirm hinzufügen',installIos:'iPhone/iPad: in Safari unten auf Teilen tippen → „Zum Home-Bildschirm“. Danach startet die Liste wie eine App, ohne Browserleiste.',installAndroid:'Startet dann im Vollbild wie eine App – auch mit schlechtem Empfang im Laden (zuletzt geladene Liste bleibt sichtbar).',installFramed:'Du siehst die App gerade in einem eingebetteten Fenster – Installieren geht nur direkt im Browser. Diesen Link im Browser öffnen:',installAndroidManual:'Android: in Chrome oben rechts ⋮ → „App installieren“ bzw. „Zum Startbildschirm hinzufügen“. Danach startet die Liste im Vollbild – und ohne Empfang bleibt die zuletzt geladene Liste sichtbar.',installDesktop:'Am Computer: Installieren-Symbol rechts in der Adressleiste (Chrome/Edge). Am Handy den Link in Safari bzw. Chrome öffnen.',installed:'✓ Läuft als installierte App. Ohne Empfang bleibt die zuletzt geladene Liste sichtbar.',offline:'Offline – zeige zuletzt geladene Daten',impTitle:'Rezept per Link importieren',impBtn:'Importieren',impHint:'Link von Chefkoch, Lecker, Kochbar, BBC Good Food … einfügen. Zutaten werden erkannt, auf 4 Portionen umgerechnet und gegen die Wochenangebote bewertet.',impWorking:'Lese Rezept …',impDone:'importiert',impMapped:'Zutaten erkannt',impNew:'neu (Preis geschätzt)',impPantry:'Vorrat',source:'Original',removeRec:'Rezept entfernen',travelMode:'Reise',travelInfo:'Nächste Filialen & Entfernungen aus OpenStreetMap',rebuild:'Neu berechnen',building:'Suche Filialen in der Nähe …',fuel:'Fahrtkosten',diesel:'Diesel',consumption:'Verbrauch',refreshDiesel:'Dieselpreis aktualisieren',refreshFuel:'{f}-Preis aktualisieren',distances:'Filialen & Entfernungen',liveDiesel:'Live-Preis',fuelHint:'Tankstellenpreise im Umkreis des aktuellen Orts (clever-tanken). Leeres Feld = Live-Preis. Entfernungen einfach ab Zuhause bzw. Reise-PLZ.',
  shTitle:'Weitere Läden',shHint:'Schuhläden, Elektromärkte, Metzger … ohne Prospekt im Netz. Tauchen im Plan mit heutigen Öffnungszeiten auf und können als Zwischenstopp in die Route.',shAdd:'Laden hinzufügen',shEdit:'Laden bearbeiten',shName:'Name',shCat:'Art',shTown:'Ort',shAddr:'Adresse (für die Route)',shHours:'Öffnungszeiten',shHoursHint:'Kurzform: Mo-Fr 09:00-19:00; Sa 09:00-18:00 · Mittagspause: Tu,Th,Fr 10:00-12:30,14:30-18:00',shUrl:'Prospekt / Website',shPhone:'Telefon',shNote:'Notiz',shSave:'Speichern',shDel:'Löschen',shDelQ:'Laden löschen?',shNone:'Noch keine eigenen Läden.',shSuggest:'Vorschläge für deine Gegend übernehmen',shSuggested:'Vorschläge übernommen – Adressen werden im Hintergrund gesucht',shSaved:'Laden gespeichert',shDeleted:'Laden gelöscht',shClosedToday:'heute geschlossen',shOpen:'offen',shClosedNow:'jetzt geschlossen',shNoGeo:'keine Koordinaten – Adresse eintragen',shApprox:'≈ Ortsmitte – Adresse eintragen',shInRoute:'Schalter = Zwischenstopp in der Route',shPlanTitle:'Weitere Läden',shProspekt:'Prospekt',
  catSchuhe:'Schuhe',catElektronik:'Elektronik',catKleidung:'Kleidung',catMetzger:'Metzger',catBaecker:'Bäcker',catHofladen:'Hofladen',catApotheke:'Apotheke',catBaumarkt:'Baumarkt',catSonstiges:'Sonstiges',
  online:'Online-Preis',onlineUrl:'Link (Shop / Idealo)',onlineCmp:'Online vergleichen',eanLink:'EAN bei PriceInfo',onlineBuy:'Online bestellen',onlineBack:'Doch im Laden',onlineTitle:'Online günstiger',onlineOrder:'Online-Bestellung',onlineVs:'statt',onlineHint:'Preis aus Idealo/Geizhals eintragen – der Plan rechnet ihn gegen das beste lokale Angebot.',onlineSum:'Summe online',
  sLocation:'Ort / PLZ',sData:'Daten',sHealth:'Dienste & Datenpflege',updated:'Zuletzt aktualisiert',nextAuto:'Nächste Auto-Aktualisierung',theme:'Darstellung',themeAuto:'folgt dem System (hell/dunkel)',reset:'Haken entfernen',logout:'PIN abmelden',
  footer:'Quelle: marktguru Wochenangebote. Automatische Aktualisierung montags 07:00.',
  bestOne:'Beste Einzel-Filiale',bestTwo:'Beste 2 Filialen',covers:'deckt',of:'von',items:'Artikeln',drive:'Fahrt',goods:'Waren',total:'Gesamt',incl:'inkl. Fahrt',saving:'Ersparnis',notOnOffer:'Ohne Angebot (überall normal kaufen)',elsewhere:'Dort nicht im Angebot',worth:'2. Filiale lohnt sich auch nach Fahrtkosten',notWorth:'2. Filiale lohnt sich nach Fahrtkosten nicht',details:'Details',alt:'Alternative',commissary:'Commissary',
  name:'Name',query:'Suchbegriff (-wort schließt aus)',size:'Größe',qty:'Anzahl',usual:'Normalpreis €',lastPrice:'Letzter Preis $',estimated:'geschätzt',offers:'Angebote diese Woche',noOffer:'Kein Angebot diese Woche',save:'Speichern',del:'Löschen',confirmDel:'Artikel löschen?',saves:'spart',moveTo:'Kategorie',local:'Deutsche Märkte',
  suggest:'Rezepte vorschlagen',more:'Mehr Vorschläge',migrate:'Zutaten übernehmen',portions:'Portionen',perPortion:'pro Portion',onDeal:'im Angebot',min:'Min',pantry:'Vorrat',firstRun:'Lade Angebote für ~50 Zutaten …',selectedN:'ausgewählt',migrated:'übernommen',noSel:'Rezepte anhaken, dann Zutaten übernehmen.',recipeHint:'Der Rezept-Katalog wird nach den aktuellen Angeboten bewertet. Antippen = Zutaten & Zubereitung, Kreis = diese Woche kochen.',added:'Hinzugefügt',updatedN:'aktualisiert',noOfferStar:'* kein Angebot – Normalpreis',
  refreshing:'Aktualisiere …',refreshed:'Angebote aktualisiert',refresh:'Jetzt aktualisieren',store:'Filiale',town:'Ort',km:'km einfach',
  rcTitle:'Kassenbon',rcScan:'📷 Kassenbon fotografieren',rcTotal:'Nur Summe eingeben',rcSkip:'Ohne Bon speichern',rcHint:'Der Bon wird auf dem eigenen Rechner gelesen (keine Cloud). Das Foto wird danach gelöscht – nur die Zeilen bleiben.',rcHintQuality:'Tipp: Bon flach auf dunklen Untergrund legen, gutes Licht, Foto nah und gerade. Lange Bons: in zwei Fotos (nacheinander scannen).',rcReading:'Bon wird gelesen … das dauert auf dem kleinen Rechner 20–90 Sekunden.',rcStore:'Laden',rcDate:'Datum',rcSum:'Summe laut Bon',rcLines:'Zeilen vom Bon',rcLinesSum:'Summe der Zeilen',rcOk:'✓ stimmt mit dem Bon überein',rcDiff:'weicht vom Bon ab – Zeilen prüfen',rcAssign:'zuordnen …',rcNew:'➕ neu (nicht auf der Liste)',rcIgnore:'ignorieren',rcMore:'Weiteres Foto',rcApply:'Übernehmen',rcNone:'Keine Artikelzeilen erkannt – Foto bitte näher und schärfer aufnehmen.',rcErr:'Bon konnte nicht gelesen werden',rcCheck:'Preis unsicher – bitte prüfen',rcUnread:'Preis nicht lesbar – bitte eintragen',rcNoOcr:'Texterkennung ist auf dem Rechner nicht installiert (sudo apt install tesseract-ocr tesseract-ocr-deu python3-pil).',rcTripSaved:'Einkauf mit Kassenbon gespeichert',rcPlanBtn:'📷 Kassenbon scannen',rcPlanHint:'Bon ohne Einkaufsmodus erfassen – bezahlte Preise landen in der Preis-Historie.',rcMatched:'{n} von {m} Zeilen automatisch zugeordnet',rcTimeout:'Zeitüberschreitung – bitte noch einmal versuchen.',rcDeposit:'Pfand'},
 en:{title:'Shopping list',tabList:'List',tabPlan:'Plan',tabRec:'Recipes',addLocal:'Add item …',addUS:'Add US item …',filter:'Search …',addTitle:'New item',addBtn:'Add',deleted:'deleted',undo:'Undo',swipeHint:'Tap = details · swipe right = buy · swipe left = delete',paidQ:'Receipt total (€)? Leave empty to skip',paid:'paid',planned:'planned',staple:'Staple (pantry item)',staplesTitle:'Out of stock?',stapleHint:'Tap to put the item on the list',shareList:'Share list',aisleHint:'Order of your last trip',devices:'Signed-in devices',devThis:'this device',devLegacy:'Legacy sign-in (pre-v40) – one shared key',devRename:'Rename',devRevoke:'Sign out',devAll:'Sign out all other devices',devAllQ:'Sign out all other devices? They will have to enter the PIN again.',devNameQ:'Name for this device (e.g. “Grandma’s phone”)',devSeen:'last',stale:'Offers are {d} days old – the weekly refresh did not run (Settings › Status).',dealSwipeHint:'Swipe right = pin to top · swipe left = hide',dealHidden:'Ad hidden',dealPinned:'Pinned',dealUnpinned:'Unpinned',dealShowHidden:'{n} hidden – bring back',dealPin:'Pin',dealHide:'Hide',noMatch:'No match',us:'Commissary (US)',
  noneChecked:'Nothing checked – tick what you need this week in the list.',noSearch:'No offers loaded yet – refresh (top right).',
  apply:'Apply',home:'Home',zipHint:'Home = your postcode (several separated by commas, e.g. village + the town you shop in). When travelling just enter another postcode – nearby stores and distances are then worked out for that place automatically.',setHome:'Set as home',homeIs:'Home',setupTitle:'Welcome! Please enter your postcode first.',firstRunHint:'The app then looks up deals, stores and distances around that place (OpenStreetMap, may take 1–2 minutes).',expertBranch:'expert branch (slug from the URL, e.g. wittlich)',about:'About this app',donate:'Support ♥',aboutText:'Private, self-hosted shopping list. Unofficial sources: deals from marktguru and a few retailer pages, maps/addresses © OpenStreetMap contributors (Nominatim/OSRM), barcodes from Open Food Facts (ODbL), fuel prices clever-tanken.de. Prices without guarantee – the shelf always wins.',zipBad:'Enter a 5-digit German postcode.',
  rbNew:'Own recipe',rbEdit:'Edit recipe',rbName:'Title',rbTime:'Minutes',rbIng:'Ingredients – one per line, with amount',rbSteps:'Method',rbTags:'Tags (comma)',rbPhoto:'Photo',rbPhotoHint:'stored downsized',rbSaved:'Recipe saved',rbEditBtn:'Edit',rbOwn:'Own',cancel:'Cancel',storesTitle:'Stores',storesHint:'Tap = on/off. Green = active, number = deals this week. Switched-off stores disappear from Deals, Plan and recipes.',storesNone:'No deals loaded yet.',storesOff:'off',noOffersWeek:'no deals this week',hOffers:'Offers (marktguru)',hDiesel:'Fuel price (clever-tanken)',hBarcode:'Product database (Open Food Facts)',hGeo:'Maps (OpenStreetMap)',hImport:'Recipe import',hBackup:'Nightly backup',dupesTitle:'Duplicate items?',merge:'Merge',usuallyAt:'usually at',usuallyHere:'usually bought here',readd:'Add again?',every:'about every',days:'days',lowest:'Lowest price in',weeks:'weeks',usually:'usually',leftoverQ:'You bought these only recently – maybe still at home?',boughtAgo:'bought',leftoverAct:'OK = remove them from the list, Cancel = keep',voice:'Add by voice',voiceHint:'🎙 Tap and speak: “milk, butter and 2 peppers”',listening:'🎙 Listening …',voiceErr:'Speech input failed:',share:'Share list',copied:'Copied to clipboard',backup:'Backup (.zip)',profPin:'Profile PIN',famTag:'Family',recEmpty:'No suggestions for this week yet – tap “Suggest recipes” above. Picks are based on this week’s offers.',famPinLbl:'Family PIN',famAdd:'Add member',famMemberQ:'Name of the family member:',famJoin:'Unlock another family (PIN)',famPinQ:'Family PIN:',famJoined:'Family unlocked',famNone:'No family unlocked – enter a family PIN or create a new family.',famPinSet:'Family PIN (protects all members; empty = remove):',famDelQ:'Permanently delete family “{n}” with all members, lists, recipes and history?',profPinQ:'PIN for profile “{n}”:',profPinSet:'New PIN for this profile (empty = remove PIN):',profPinOn:'🔒 Profile PIN set',profPinOff:'Profile PIN removed',profLocked:'Profile locked',profiles:'Profiles',profName:'Name',profZip:'ZIP',profEmoji:'Icon',profCreate:'Create new family',profHint:'Each family has a primary profile (manages members and the family PIN) and any number of members with their own lists. Other families stay invisible until their PIN is entered on this device.',onList:'on the list',profDelQ:'Permanently delete profile “{n}” with its list, recipes and history?',scan:'Scan',scanTitle:'Scan barcode',scanHint:'Hold the barcode inside the frame …',noCam:'No camera available – type the code below.',noScanner:'Scanner could not be loaded – type the code below.',scanUnknown:'not in the product database',scanUseCode:'Use anyway',scanUse:'Use',scanAgain:'Again',hideRec:'Hide recipe',hideQ:'Hide this recipe for this profile?',hidden:'Hidden',hiddenN:'hidden',unhide:'show all again',fuelType:'Fuel',uiSize:'Text size',sizeS:'Small',sizeM:'Medium',sizeL:'Large',shopStart:'Start shopping',tabDeals:'Deals',dealsSearch:'Search deals …',allStores:'All stores',dealsN:'{n} deals',dealsFrom:'from',dealsUntil:'until',dealsMore:'Load more',dealsEmpty:'No deals found.',dealsResetF:'Clear filters',dealsBuilding:'Loading deals – the first time takes 1–5 minutes …',dealsAdded:'added to the list',radius:'Range',radiusHint:'Extra postcodes that add more stores',radiusNone:'Own postcode only.',radiusBuilding:'Finding stores within range … (one-off, a few minutes)',radiusFound:'{n} extra stores via {z} postcodes:',radiusStores:'stores',dealsUpdated:'as of',toList:'Add to list',srcTitle:'More sources (not on marktguru)',extraZips:'Extra postcodes',extraZipsHint:'Fixed extra postcodes, e.g. the nearest larger town (Woolworth, KiK …)',extraZipsNone:'None. Separate several with commas (max. 4).',route:'Plan route',goingTo:'Going to',autoPlan:'Automatic',yourPick:'Your pick',bestAuto:'Cheapest plan would be',closedToday:'closed today',closesAt:'until',opensAt:'from',sortStore:'By store',sortAZ:'A–Z',noOfferGrp:'No offer',notInPlan:'not in plan',closedNow:'closed now',when:'When',modeNow:'Shopping now',modeAhead:'Planning ahead',modeNowHint:'Stores that are closed or close before you arrive are left out.',modeAheadHint:'All stores are considered – opening hours shown as a hint only.',chosenN:'selected',active:'Active',savedShort:'saved',rename:'Rename',delete:'Delete',noHoursYet:'opening hours appear after the first route',closedSoonNote:'Left out for today (closed / closes before arrival) – tap above to force',routeTitle:'Driving route',routeBuilding:'Locating stores (one-off, about 20 s) …',routeNone:'No store located – try “Recalculate” under Travel.',routeHome:'Home',routeBack:'back',routeOpen:'Open in Google Maps',routeApple:'Apple Maps (1st stop)',routeUnknown:'not located',routeNote:'Shortest round trip over the chosen stores (road km from OpenStreetMap). Google Maps takes all stops in this order.',shopping:'Shopping',otherStore:'Other / any store',inCart:'In cart',finishTrip:'Finish trip',resumeTrip:'Resume the trip you started?',abortTrip:'Nothing ticked – discard this trip?',finishQ:'{n} items bought. Remove bought items from the list? (Cancel = keep list, trip is saved anyway)',tripSaved:'Trip saved',spending:'Spending',thisMonth:'this month',fuelShort:'fuel',histNote:'Monthly totals (goods + fuel) from finished trips. Recent trips:',delTrip:'Delete this trip from history?',warming:'Recipe deals are being refreshed in the background …',installTitle:'Install as an app',setupHint:'Setting up another phone? Setup page with QR code:',installBtn:'Add to home screen',installIos:'iPhone/iPad: in Safari tap Share → “Add to Home Screen”. The list then opens like an app, without browser bars.',installAndroid:'Opens full-screen like an app – and the last loaded list stays visible when the shop has no signal.',installFramed:'You are viewing the app inside an embedded panel – installing only works directly in the browser. Open this link in your browser:',installAndroidManual:'Android: in Chrome tap ⋮ (top right) → “Install app” or “Add to Home screen”. The list then opens full-screen – and stays visible with no signal.',installDesktop:'On a computer: use the install icon at the right end of the address bar (Chrome/Edge). On a phone, open the link in Safari or Chrome.',installed:'✓ Running as an installed app. The last loaded list stays visible without signal.',offline:'Offline – showing last loaded data',impTitle:'Import a recipe from a link',impBtn:'Import',impHint:'Paste a link from Chefkoch, Lecker, BBC Good Food, AllRecipes … Ingredients are recognised, scaled to 4 portions and scored against this week\'s offers.',impWorking:'Reading recipe …',impDone:'imported',impMapped:'ingredients recognised',impNew:'new (price estimated)',impPantry:'pantry',source:'Original',removeRec:'Remove recipe',travelMode:'Travel',travelInfo:'Nearest branches & distances from OpenStreetMap',rebuild:'Recalculate',building:'Finding nearby stores …',fuel:'Driving cost',diesel:'Diesel',consumption:'Consumption',refreshDiesel:'Refresh diesel price',refreshFuel:'Refresh {f} price',distances:'Stores & distances',liveDiesel:'live price',fuelHint:'Station prices around the current location (clever-tanken). Empty = live price. Distances one way from home or the travel postcode.',
  shTitle:'More shops',shHint:'Shoe shops, electronics stores, the butcher … with no leaflet online. They appear in the Plan with today\'s hours and can be added to the route as a stop.',shAdd:'Add shop',shEdit:'Edit shop',shName:'Name',shCat:'Type',shTown:'Town',shAddr:'Address (for the route)',shHours:'Opening hours',shHoursHint:'Short form: Mo-Fr 09:00-19:00; Sa 09:00-18:00 · lunch break: Tu,Th,Fr 10:00-12:30,14:30-18:00',shUrl:'Leaflet / website',shPhone:'Phone',shNote:'Note',shSave:'Save',shDel:'Delete',shDelQ:'Delete this shop?',shNone:'No own shops yet.',shSuggest:'Add suggestions for your area',shSuggested:'Suggestions added – looking up addresses in the background',shSaved:'Shop saved',shDeleted:'Shop deleted',shClosedToday:'closed today',shOpen:'open',shClosedNow:'closed now',shNoGeo:'no coordinates – enter an address',shApprox:'≈ town centre – enter an address',shInRoute:'switch = stop on the route',shPlanTitle:'More shops',shProspekt:'Leaflet',
  catSchuhe:'Shoes',catElektronik:'Electronics',catKleidung:'Clothing',catMetzger:'Butcher',catBaecker:'Bakery',catHofladen:'Farm shop',catApotheke:'Pharmacy',catBaumarkt:'DIY store',catSonstiges:'Other',
  online:'Online price',onlineUrl:'Link (shop / Idealo)',onlineCmp:'Compare online',eanLink:'EAN on PriceInfo',onlineBuy:'Order online',onlineBack:'Buy in store after all',onlineTitle:'Cheaper online',onlineOrder:'Online order',onlineVs:'instead of',onlineHint:'Enter the price you found on Idealo/Geizhals – the Plan weighs it against the best local offer.',onlineSum:'Online total',
  sLocation:'Location / postcode',sData:'Data',sHealth:'Services & housekeeping',updated:'Last updated',nextAuto:'Next auto refresh',theme:'Appearance',themeAuto:'follows system (light/dark)',reset:'Clear checkmarks',logout:'Sign out (PIN)',
  footer:'Source: marktguru weekly offers. Auto refresh Mondays 07:00.',
  bestOne:'Best single store',bestTwo:'Best 2 stores',covers:'covers',of:'of',items:'items',drive:'Drive',goods:'Goods',total:'Total',incl:'incl. driving',saving:'Savings',notOnOffer:'Not on offer (buy anywhere)',elsewhere:'Not on offer there',worth:'2nd store is worth it after fuel',notWorth:'2nd store is NOT worth it after fuel',details:'Details',alt:'Alternative',commissary:'Commissary',
  name:'Name',query:'Search term (-word excludes)',size:'Size',qty:'Quantity',usual:'Usual price €',lastPrice:'Last price $',estimated:'estimated',offers:'Offers this week',noOffer:'No offer this week',save:'Save',del:'Delete',confirmDel:'Delete item?',saves:'saves',moveTo:'Category',local:'German stores',
  suggest:'Suggest recipes',more:'More suggestions',migrate:'Add ingredients',portions:'portions',perPortion:'per portion',onDeal:'on offer',min:'min',pantry:'pantry',firstRun:'Fetching deals for ~50 ingredients …',selectedN:'selected',migrated:'added',noSel:'Check recipes, then add their ingredients.',recipeHint:'The recipe catalog is scored against this week\'s deals. Tap = ingredients & method, circle = cooking this week.',added:'Added',updatedN:'updated',noOfferStar:'* no offer – usual price',
  refreshing:'Refreshing …',refreshed:'Offers refreshed',refresh:'Refresh now',store:'Store',town:'Town',km:'km one way',
  rcTitle:'Receipt',rcScan:'📷 Photograph receipt',rcTotal:'Enter total only',rcSkip:'Save without receipt',rcHint:'The receipt is read on your own computer (no cloud). The photo is deleted afterwards – only the lines are kept.',rcHintQuality:'Tip: lay the receipt flat on a dark surface, good light, close and straight. Long receipts: two photos (scan one after the other).',rcReading:'Reading the receipt … takes 20–90 seconds on the little server.',rcStore:'Store',rcDate:'Date',rcSum:'Total on receipt',rcLines:'Receipt lines',rcLinesSum:'Sum of lines',rcOk:'✓ matches the receipt',rcDiff:'differs from the receipt – check the lines',rcAssign:'assign …',rcNew:'➕ new (not on the list)',rcIgnore:'ignore',rcMore:'Another photo',rcApply:'Apply',rcNone:'No item lines recognised – please take a closer, sharper photo.',rcErr:'Receipt could not be read',rcCheck:'Price uncertain – please check',rcUnread:'Price unreadable – please enter',rcNoOcr:'Text recognition is not installed on the server (sudo apt install tesseract-ocr tesseract-ocr-deu python3-pil).',rcTripSaved:'Trip saved with receipt',rcPlanBtn:'📷 Scan receipt',rcPlanHint:'Log a receipt without shopping mode – paid prices go into the price history.',rcMatched:'{n} of {m} lines matched automatically',rcTimeout:'Timed out – please try again.',rcDeposit:'deposit'}
};
let lang=localStorage.getItem('lang')||'de';
const t=k=>(I18N[lang][k]??I18N.de[k]??k);
function applyLang(){
  document.documentElement.lang=lang;
  document.querySelectorAll('[data-i18n]').forEach(e=>e.textContent=t(e.dataset.i18n));
  document.querySelectorAll('[data-i18n-ph]').forEach(e=>e.placeholder=t(e.dataset.i18nPh));
  $('#langBtn').textContent=lang==='de'?'EN':'DE';
}
function toggleLang(){lang=lang==='de'?'en':'de';localStorage.setItem('lang',lang);applyLang();renderAll();}

/* ---------- api / auth ---------- */
function hdrs(){return {'X-Requested-With':'shopping-list','X-Session':localStorage.getItem('sl_session')||'','X-Profile':localStorage.getItem('sl_profile')||'','X-Profile-Token':localStorage.getItem('sl_ptoken_'+(localStorage.getItem('sl_profile')||''))||'','X-Tokens':allTokens()};}
function req(u,b){if(!b)return fetch(u,{cache:'no-store',headers:hdrs()});
  return fetch(u,{method:'POST',cache:'no-store',headers:{...hdrs(),'Content-Type':'application/json'},body:JSON.stringify(b)});}
async function api(u,b){
  const r=await req(u,b);
  const txt=await r.text();let d;try{d=JSON.parse(txt)}catch(e){throw new Error(`HTTP ${r.status} – ${txt.slice(0,120)}`)}
  if(r.status===401){showPin();throw new Error(lang==='en'?'Sign-in required':'Anmeldung erforderlich');}
  if(r.status===404&&d&&d.error==='unknown profile'){localStorage.removeItem('sl_profile');location.reload();throw new Error('profile gone');}
  if(r.status===423){if(d.why==='family'?await joinFamily(d.family):await unlockProfile(d.locked))return api(u,b);throw new Error(t('profLocked'));}
  if(!r.ok||(d&&d.error))throw new Error(d&&d.error?d.error:`HTTP ${r.status}`);
  return d;}
function showPin(msg){$('#pinwrap').classList.add('on');if(lang==='en'){$('.login-sub').textContent='Weekly offers · Plan · Route';$('.login-btn').textContent='Sign in';$('.login-foot').textContent='Private access · your data stays at home';}if(msg)$('#pinmsg').textContent=msg;setTimeout(()=>$('#pininput').focus(),50);}
$('#pinform').addEventListener('submit',async e=>{
  e.preventDefault();const pin=$('#pininput').value.trim();if(!pin)return;
  const r=await req('/api/login',{pin});
  if(r.ok){const d=await r.json();localStorage.setItem('sl_session',d.token);location.reload();}
  else{let w=0;try{w=(await r.json()).retry||0;}catch(e){}$('#pinmsg').textContent=r.status===429?(lang==='en'?`Too many attempts – wait ${w} s`:`Zu viele Versuche – bitte ${w} s warten`):(lang==='en'?'Wrong PIN – please try again':'Falsche PIN – bitte erneut versuchen');$('#pininput').classList.add('shake');setTimeout(()=>$('#pininput').classList.remove('shake'),400);$('#pininput').value='';$('#pininput').focus();}
});
async function logout(){
  let ok=false;try{const r=await req('/api/logout',{});ok=r.ok;}catch(e){}
  if(!ok){localStorage.setItem('sl_pending_logout',JSON.stringify({t:localStorage.getItem('sl_session')||'',at:Date.now()}));alert(lang==='en'?'No connection – this device will be signed out on the server as soon as it is back online. Local data has been cleared.':'Keine Verbindung – das Gerät wird serverseitig abgemeldet, sobald es wieder online ist. Lokale Daten wurden gelöscht.');}
  for(const k of Object.keys(localStorage))if(k.startsWith('sl_ptoken_'))localStorage.removeItem(k);
  localStorage.removeItem('sl_session');document.cookie='sl_session=; Max-Age=0; Path=/';if(window.caches){try{for(const k of await caches.keys())await caches.delete(k);}catch(e){}}location.reload();}

/* ---------- nav ---------- */
function go(tab){
  document.querySelectorAll('.tab').forEach(b=>b.classList.toggle('on',b.dataset.tab===tab));
  document.querySelectorAll('.pane').forEach(p=>p.classList.toggle('on',p.id==='pane-'+tab));
  document.querySelector('.ib[title="Settings"]').classList.toggle('acc',tab==='set');
  if(tab!=='set')localStorage.setItem('tab',tab);window.scrollTo(0,0);
  if(tab==='deals'&&!deals.loaded)dealsLoad(true);
}
function toggleFold(el){el.classList.toggle('open');}

/* ---------- helpers ---------- */
function best(id){const r=cache.results[id];if(!r||!r.offers)return null;const it=items.find(i=>i.id===id);return r.offers.find(o=>!(it&&it.price&&pp(o)>4*it.price))||null;}
const pp=o=>o.norm!=null?o.norm:o.price;
const F=()=>meta.fuel||{consumption:6,towns:{},stores:{}};
const fuelName=()=>({diesel:'Diesel',e10:'Super E10',e5:'Super E5'})[F().fuel_type||'diesel'];
const dieselPrice=()=>F().price_manual||(cache.diesel&&cache.diesel.price)||null;
const townOf=st=>F().stores[st]||Object.keys(F().towns)[0]||'?';
const kmOf=st=>{const f=F();const tw=f.stores[st];if(tw&&f.towns[tw]!=null)return f.towns[tw];const v=Object.values(f.towns);return v.length?Math.round(v.reduce((a,b)=>a+b,0)/v.length):10;};
function tripKm(set){if(!set.length)return 0;if(set.length===1)return 2*kmOf(set[0]);if(set.length>2){const ks=set.map(kmOf);return 2*Math.max(...ks)+(set.length-1)*4;}const [a,b]=set,da=kmOf(a),db=kmOf(b);return townOf(a)===townOf(b)?2*Math.max(da,db)+2:da+db+Math.abs(da-db)+3;}
const fuelCost=km=>{const p=dieselPrice();return p?km*F().consumption/100*p:0;};
const amtTxt=(a,u)=>u==='kg'?(a<1?`${Math.round(a*1000)} g`:`${+a.toFixed(2)} kg`):u==='l'?(a<1?`${Math.round(a*1000)} ml`:`${+a.toFixed(2)} l`):`${+a.toFixed(0)} Stk`;

/* ---------- load ---------- */
let profiles=[];
let readd=[],pstats={};
let usualStore={},health={},dupes=[];
function inflate(c){for(const r of Object.values(c.results||{})){if(!r.byStore){r.byStore={};for(const o of r.offers||[]){if(!(o.store in r.byStore))r.byStore[o.store]=o;}}}return c;}
function renderStale(){const el=$('#stale');if(!el)return;const s=meta.source||{};el.style.display=s.stale&&s.stale_days!=null?'':'none';el.innerHTML=s.stale&&s.stale_days!=null?'⚠️ '+esc(t('stale').replace('{d}',Math.round(s.stale_days)))+` · <a href="#" class="acc" onclick="runSearch();return false">${t('refresh')} ↗</a>`:'';}
/* SEC-19: a sign-out that could not reach the server is finished *before* anything else runs. The flag lives independently of the
   session token (cookie-only sign-ins have none); while it is set the app stays on the PIN screen and retries on 'online'. */
async function finishPendingLogout(){const raw=localStorage.getItem('sl_pending_logout');if(!raw)return true;
  let p={};try{p=JSON.parse(raw)||{};}catch(e){p={t:raw};}
  try{const r=await fetch('/api/logout',{method:'POST',cache:'no-store',credentials:'same-origin',headers:{'X-Requested-With':'shopping-list','X-Session':p.t||'','Content-Type':'application/json'},body:'{}'});
    if(r.ok||r.status===401){localStorage.removeItem('sl_pending_logout');return true;}}catch(e){}
  return false;}
function pendingLogoutScreen(){showPin(lang==='en'?'Sign-out pending – waiting for a connection to the server. Local data is locked.':'Abmeldung ausstehend – warte auf Verbindung zum Server. Lokale Daten sind gesperrt.');
  $('#pinform').querySelector('button').disabled=true;
  window.addEventListener('online',async()=>{if(await finishPendingLogout())location.reload();},{once:true});
  setTimeout(async()=>{if(await finishPendingLogout())location.reload();},15000);}
async function load(){try{const a=await api('/api/auth');if(a&&a.token){localStorage.setItem('sl_session',a.token);}}catch(e){}
  const b=await api('/api/boot');({items,meta,history:hist,profiles,readd,prices:pstats,usualStore,health,dupes}=b);cache=inflate(b.offers);if(!profiles.length){openProfiles();toast(t('famNone'));return;}if(!profiles.some(p=>p.id===localStorage.getItem('sl_profile'))){localStorage.setItem('sl_profile',profiles[0].id);return load();}renderAll();if(meta.setup_needed&&!window._setupShown){window._setupShown=true;go('set');toast(t('setupTitle'));}}
async function loadRecipes(){try{rec=await api('/api/recipes',{});renderRecipes();}catch(e){console.warn(e)}}
function renderAll(){renderStale();const cp=profiles.find(p=>p.id===localStorage.getItem('sl_profile'));if(cp)$('#profBtn').textContent=`${cp.emoji||''} ${cp.name}`;const pl=document.querySelector('[data-i18n="profPin"]');if(pl)pl.textContent=cp&&cp.primary?t('famPinLbl'):t('profPin');renderList();renderPlan();renderRecipes();renderSettings();}

/* ---------- LIST ---------- */
function rowHTML(it,ov){
  const isUS=it.cat==='commissary',b=isUS?null:(ov&&ov.o)||best(it.id);
  let right='';
  if(isUS) right=`<div class="pr"><div class="p" style="color:var(--us)">${it.price?usd(it.price):'<span class="mut">–</span>'}</div>${it.price_est&&it.price?`<div class="xs mut">≈ ${t('estimated')}</div>`:''}</div>`;
  else if(b){const ps=pstats[it.name.toLowerCase()];const low=ps&&ps.n>=2&&pp(b)<=ps.min;
    const inGrp=ov&&ov.grp===b.store;
    right=`<div class="pr"><div class="p">${eur(pp(b))}</div><div class="xs mut">${inGrp?'':esc(b.store)}${it.price&&it.price>pp(b)?`${inGrp?'':' · '}<span class="warn">−${eur(it.price-pp(b))}</span>`:''}</div>${low?`<div class="xs acc b">▼ ${t('lowest')} ${ps.weeks} ${t('weeks')}</div>`:''}</div>`;}
  else right=`<div class="pr"><div class="xs mut">${cache.updated?t('noOffer'):''}</div></div>`;
  return `<div class="sw ${it.checked?'on':''}"><div class="swbg"><span class="l">${it.checked?'↩':'✓'}</span><span class="r">🗑</span></div><div class="it ${it.checked?'on':''}" data-id="${it.id}">
    <div class="cb" data-act="check" data-id="${it.id}">${it.checked?'<svg class="ic" style="width:14px;height:14px;stroke-width:3"><use href="#i-check"/></svg>':''}</div>
    <div class="nm"><div>${esc(it.name)}${it.tag&&it.checked?` <span class="chip w" style="vertical-align:middle">${esc(it.tag)}</span>`:''}</div><div class="xs mut">${esc(it.size||'')}${it.qty?` · ×${esc(it.qty)}`:''}${it.price_learned&&it.price?` · ${t('usually')} ${eur(it.price)}`:''}${it.online!=null?` · 🛒 ${eur(it.online)}${it.buy_online?' ✓':''}`:''}</div></div>${right}</div></div>`;
}
function renderList(){
  const q=($('#filter').value||'').trim().toLowerCase();$('#filterX').style.display=q?'':'none';
  const hit=i=>!q||(i.name+' '+(i.query||'')).toLowerCase().includes(q);
  const loc=items.filter(i=>i.cat!=='commissary'&&hit(i)),us=items.filter(i=>i.cat==='commissary'&&hit(i));
  const sort=a=>[...a].sort((x,y)=>(y.checked-x.checked)||x.name.localeCompare(y.name,'de'));
  const byStore=localStorage.getItem('sl_sort')!=='az';
  const grouped=a=>{const on=a.filter(i=>i.checked),off=sort(a.filter(i=>!i.checked));if(!on.length||!byStore||!cache.updated)return sort(a).map(i=>rowHTML(i)).join('');
    const {main}=currentPlan();const assign={};if(main)for(const st of main.set)for(const x of main.assign[st])assign[x.it.id]={st,p:x.p};
    const grp={},sav={},tot={};for(const it of on){const a2=assign[it.id];const b=a2?null:best(it.id);const st=a2?a2.st:(b?b.store:'');const p=a2?a2.p:(b?pp(b):Number(it.price||0));
      const sv=it.price&&p<it.price?it.price-p:0;const o=st?offerAt(it,st):null;(grp[st]=grp[st]||[]).push({it,sv,o});sav[st]=(sav[st]||0)+sv;tot[st]=(tot[st]||0)+(p||0);}
    const order=Object.keys(grp).sort((x,y)=>(main&&main.set.includes(y))-(main&&main.set.includes(x))||(y!=='')-(x!=='')||grp[y].length-grp[x].length);
    const hrs=st=>{const h=(F().hours||{})[st];if(!h)return '';if(h.text==='geschlossen')return `<span class="hr warn">${t('closedToday')}</span>`;if(h.open&&h.closes)return `<span class="hr">${t('closesAt')} ${h.closes}</span>`;if(!h.open&&h.opens)return `<span class="hr">${t('opensAt')} ${h.opens}</span>`;return h.open?'':`<span class="hr warn">${t('closedNow')}</span>`;};
    return order.map(st=>`<div class="grp-h"><div class="l"><span class="n">${st?esc(st):t('noOfferGrp')}</span><span class="cnt">${grp[st].length}</span>${st&&main&&!main.set.includes(st)?`<span class="hr warn">${t('notInPlan')}</span>`:(st?hrs(st):'')}</div><div class="r">${tot[st]?eur(tot[st]):''}${sav[st]>0?`<span class="sv">−${eur(sav[st])} ${t('savedShort')}</span>`:''}</div></div>`+grp[st].sort((x,y)=>y.sv-x.sv||x.it.name.localeCompare(y.it.name,'de')).map(x=>rowHTML(x.it,x.o?{o:x.o,grp:st}:null)).join('')).join('')+off.map(i=>rowHTML(i)).join('');};
  const staples=!q?items.filter(i=>i.staple&&!i.checked).sort((a,b)=>a.name.localeCompare(b.name,'de')):[];
  const sstrip=staples.length?`<div class="readd"><span class="xs mut" style="margin-right:4px" title="${t('stapleHint')}">🧺 ${t('staplesTitle')}</span>${staples.map(i=>`<button type="button" class="chip" onclick="toggle(${i.id},true)">${esc(i.name)}</button>`).join('')}</div>`:'';
  const strip=sstrip+((!q&&readd.length)?`<div class="readd"><span class="xs mut" style="margin-right:4px">${t('readd')}</span>${readd.map(r=>`<button type="button" class="chip" data-id="${esc(r.id??'')}" data-n="${esc(r.name)}" onclick="readdOne(this.dataset.id===''?null:+this.dataset.id,this.dataset.n)" title="${t('every')} ${r.every} ${t('days')}">+ ${esc(r.name)}</button>`).join('')}</div>`:'');
  $('#list').innerHTML=strip+(loc.length?grouped(loc):`<div class="empty">${q?t('noMatch'):t('addLocal')}</div>`);
  $('#uslist').innerHTML=us.length?sort(us).map(i=>rowHTML(i)).join(''):`<div class="empty">${q?t('noMatch'):t('addUS')}</div>`;
  if(q&&us.length)$('#usSec').classList.add('open');
  $('#usCount').textContent=us.length;
  const n=items.filter(i=>i.checked).length; const badge=$('#nList'); badge.style.display=n?'':'none'; badge.textContent=n;
  $('#listStatus').innerHTML=`${t('swipeHint')} · <a href="#" class="acc" onclick="localStorage.setItem('sl_sort',${byStore?"'az'":"'store'"});renderList();return false">${byStore?t('sortAZ'):t('sortStore')} ↗</a> · <a href="#" class="acc" onclick="shareList();return false">${t('shareList')} ↗</a>`;
  if(meta.zips){const home=(meta.base_zips||meta.zips)===meta.default_zips;$('#where').textContent=home?(F().home||meta.zips.split(',')[0]):(lang==='de'?'Reise · ':'Travel · ')+(F().home||meta.zips.split(',')[0]);}
}
document.addEventListener('click',e=>{
  if(swipe.block){e.stopPropagation();e.preventDefault();return;}
  const cb=e.target.closest('[data-act="check"]'); if(cb){e.stopPropagation();toggle(+cb.dataset.id,!items.find(i=>i.id==cb.dataset.id).checked);return;}
  const row=e.target.closest('.it'); if(row&&!e.target.closest('.dr')){openDrawer(+row.dataset.id);return;}
  const rh=e.target.closest('.rc .h'); if(rh){const id=rh.dataset.id;if(e.target.closest('[data-act="rsel"]'))return;openRec.has(id)?openRec.delete(id):openRec.add(id);renderRecipes();}
});
function patchRow(id){const it=items.find(i=>i.id===id);const old=document.querySelector(`.it[data-id="${id}"]`);if(!old||!it){renderList();return;}
  const wrap=old.closest('.sw');const tmp=document.createElement('div');tmp.innerHTML=rowHTML(it);wrap.replaceWith(tmp.firstElementChild);
  const n=items.filter(i=>i.checked).length,badge=$('#nList');badge.style.display=n?'':'none';badge.textContent=n;}
async function toggle(id,c){const it=items.find(i=>i.id===id);if(it){it.checked=c;patchRow(id);}
  try{items=await api('/api/items/'+id,{checked:c});}catch(e){toast('⚠️ '+e.message);await load();return;}
  clearTimeout(toggle._t);toggle._t=setTimeout(()=>{renderList();renderPlan();},900);}
function openAdd(){
  openId=null;
  $('#drbody').innerHTML=`
   <div class="hd"><h3>${t('addTitle')}</h3><button class="ib" onclick="closeDrawer()"><svg class="ic"><use href="#i-x"/></svg></button></div>
   <form onsubmit="addItem(event)">
   <div class="grid">
     <div class="f full"><label>${t('name')}</label><div class="row2"><input id="aN" required autocomplete="off" placeholder="${t('addLocal')}" style="flex:1"><button type="button" class="btn s g" onclick="scanOpen()" title="${t('scanTitle')}">▦ ${t('scan')}</button>${speechOK()?`<button type="button" class="btn s g" id="micBtn" onclick="voiceAdd()" title="${t('voice')}">🎙</button>`:''}</div></div>
     ${speechOK()?`<div class="f full xs mut" id="micHint">${t('voiceHint')}</div>`:''}
     <div class="f"><label>${t('size')}</label><input id="aS" placeholder="250 g · 1 l · 10 Stk"></div>
     <div class="f"><label>${t('qty')}</label><input id="aQ" placeholder="1"></div>
     <div class="f full"><label>${t('moveTo')}</label><select id="aC"><option value="local">${t('local')}</option><option value="commissary">${t('us')}</option></select></div>
   </div>
   <button class="btn" type="submit" style="width:100%;margin-top:12px">${t('addBtn')}</button></form>`;
  $('#drawer').classList.add('on');setTimeout(()=>$('#aN').focus(),80);
}
async function addItem(e){
  e.preventDefault();const name=$('#aN').value.trim();if(!name)return;const cat=$('#aC').value,size=$('#aS').value.trim(),qty=$('#aQ').value.trim();
  try{items=await api('/api/items',{name,cat,size,qty});closeDrawer();renderList();toast(`+ ${name}`);
    if(cat==='local'){const nid=Math.max(...items.map(i=>i.id));try{cache=inflate(await api('/api/search',{ids:[nid]}));}catch(e){}renderList();renderPlan();}}
  catch(err){toast('⚠️ '+err.message);}
}
let lastDel=null;
async function delQuick(id){
  const it=items.find(i=>i.id===id);if(!it)return;lastDel={...it};
  items=await api('/api/items/'+id,{_delete:true});renderList();renderPlan();
  const e=$('#toast');e.innerHTML=`${esc(it.name)} ${t('deleted')}<button class="u" onclick="undoDel()">${t('undo')}</button>`;e.classList.add('on');clearTimeout(e._t);e._t=setTimeout(()=>e.classList.remove('on'),5000);
}
async function undoDel(){
  if(!lastDel)return;const d=lastDel;lastDel=null;$('#toast').classList.remove('on');
  const body={name:d.name,cat:d.cat||'local',size:d.size||'',qty:d.qty||'',query:d.query||d.name,checked:!!d.checked};if(d.price!=null)body.price=d.price;if(d.price_est)body.price_est=true;
  try{items=await api('/api/items',body);const nid=Math.max(...items.map(i=>i.id));renderList();if(body.cat==='local'){try{cache=inflate(await api('/api/search',{ids:[nid]}));}catch(e){}}renderList();renderPlan();}catch(err){toast('⚠️ '+err.message);}
}
/* ---------- swipe gestures ---------- */
const swipe={el:null,x0:0,y0:0,dx:0,dir:null,block:false};
document.addEventListener('touchstart',e=>{const el=e.target.closest('.it,.deal');if(!el)return;swipe.el=el;swipe.x0=e.touches[0].clientX;swipe.y0=e.touches[0].clientY;swipe.dx=0;swipe.dir=null;},{passive:true});
document.addEventListener('touchmove',e=>{
  if(!swipe.el)return;const dx=e.touches[0].clientX-swipe.x0,dy=e.touches[0].clientY-swipe.y0;
  if(swipe.dir===null){if(Math.abs(dx)<8&&Math.abs(dy)<8)return;swipe.dir=Math.abs(dx)>Math.abs(dy)?'h':'v';if(swipe.dir==='h')swipe.el.classList.add('drag');}
  if(swipe.dir!=='h')return;
  e.preventDefault();swipe.dx=Math.max(-120,Math.min(120,dx));swipe.el.style.transform=`translateX(${swipe.dx}px)`;
  const p=swipe.el.parentElement;p.classList.toggle('sl',swipe.dx>0);p.classList.toggle('sr',swipe.dx<0);
},{passive:false});
document.addEventListener('touchend',()=>{
  const el=swipe.el;if(!el)return;swipe.el=null;const dx=swipe.dx,id=+el.dataset.id;el.classList.remove('drag');
  if(swipe.dir==='h'){swipe.block=true;setTimeout(()=>swipe.block=false,350);}
  if(el.classList.contains('deal')){const oid=el.dataset.oid;if(dx>70){el.style.transform='translateX(0)';dealMark(oid,el.dataset.pinned==='1'?'unpin':'pin');}else if(dx<-70){el.style.transform='translateX(-110%)';setTimeout(()=>dealMark(oid,'hide'),180);}else{el.style.transform='translateX(0)';setTimeout(()=>{const p=el.parentElement;if(p)p.classList.remove('sl','sr');},200);}return;}
  if(dx>70){el.style.transform='translateX(0)';const it=items.find(i=>i.id===id);if(it)toggle(id,!it.checked);}
  else if(dx<-70){el.style.transform='translateX(-110%)';setTimeout(()=>delQuick(id),180);}
  else{el.style.transform='translateX(0)';setTimeout(()=>{const p=el.parentElement;if(p){p.classList.remove('sl','sr');}},200);}
});

/* ---------- DRAWER ---------- */
const CMP_SITES=[['Idealo',q=>'https://www.idealo.de/preisvergleich/MainSearchProductCategory.html?q='+q],['Geizhals',q=>'https://geizhals.de/?fs='+q],['Google',q=>'https://www.google.com/search?tbm=shop&q='+q]];
// An unknown scan saved via "Use code" has a display prefix, not part of the EAN.
function comparisonEan(text){
  const match=/^(?:EAN\s+)?(\d{13})$/i.exec(text.trim());
  if(!match||/^0+$/.test(match[1]))return '';
  const code=match[1];
  let sum=0;
  for(let i=0;i<code.length;i++)sum+=Number(code[i])*(i%2?3:1);
  return sum%10===0?code:'';
}
function cmpLinks(it){
  const text=it.query||it.name;
  const code=comparisonEan(text);
  const q=encodeURIComponent(code||text.replace(/\s-\S+/g,'').trim());
  const sites=code?[...CMP_SITES,[t('eanLink'),q=>'https://de.priceinfo.eu/search?q='+q]]:CMP_SITES;
  return sites.map(([n,f])=>`<a class="chip" href="${f(q)}" target="_blank" rel="noopener noreferrer">${n} ↗</a>`).join('');
}
function openDrawer(id){
  const it=items.find(i=>i.id===id);if(!it)return;openId=id;
  const isUS=it.cat==='commissary',r=cache.results[id];
  const offers=(!isUS&&r&&r.offers)||[];
  $('#drbody').innerHTML=`
   <div class="hd"><h3>${esc(it.name)}</h3><button class="ib" onclick="closeDrawer()"><svg class="ic"><use href="#i-x"/></svg></button></div>
   <div class="grid">
     <div class="f" style="grid-column:1/-1"><label>${t('name')}</label><input id="eN" value="${esc(it.name)}"></div>
     ${isUS?'':`<div class="f" style="grid-column:1/-1"><label>${t('query')}</label><input id="eQ" value="${esc(it.query||'')}"></div>`}
     <div class="f"><label>${t('size')}</label><input id="eS" value="${esc(it.size||'')}" placeholder="250 g · 1 l · 10 Stk"></div>
     <div class="f"><label>${t('qty')}</label><input id="eA" value="${esc(it.qty||'')}" placeholder="1"></div>
     <div class="f"><label>${isUS?t('lastPrice'):t('usual')}${it.price_est?` <span class="chip w">≈ ${t('estimated')}</span>`:''}</label><input id="eP" type="number" step="0.01" min="0" value="${it.price??''}"></div>
     ${isUS?'':`<div class="f"><label>${t('online')} €</label><input id="eO" type="number" step="0.01" min="0" value="${it.online??''}" placeholder="59.90"></div>
     <div class="f"><label>${t('onlineUrl')}</label><input id="eOU" type="url" inputmode="url" value="${esc(it.online_url||'')}" placeholder="https://"></div>
     <div class="f" style="grid-column:1/-1"><div class="xs mut" style="margin-bottom:4px">${t('onlineCmp')} · ${t('onlineHint')}</div><div style="display:flex;gap:6px;flex-wrap:wrap">${cmpLinks(it)}</div></div>`}
     <div class="f" style="grid-column:1/-1"><label style="display:flex;gap:8px;align-items:center;text-transform:none;letter-spacing:0"><input type="checkbox" id="eStaple" ${it.staple?'checked':''}> ${t('staple')}</label></div>
     <div class="f"><label>${t('moveTo')}</label><select id="eC"><option value="local" ${!isUS?'selected':''}>${t('local')}</option><option value="commissary" ${isUS?'selected':''}>${t('commissary')}</option></select></div>
   </div>
   <div class="row2" style="margin:12px 0 4px;justify-content:space-between">
     <button class="btn s g" style="color:#c33;background:transparent" onclick="del(${id})"><svg class="ic" style="width:15px;height:15px"><use href="#i-trash"/></svg> ${t('del')}</button>
     <button class="btn" onclick="saveDrawer(${id})">${t('save')}</button>
   </div>
   ${isUS?'':`<h2 style="margin:14px 0 4px;font-size:0.8rem;letter-spacing:.06em;text-transform:uppercase" class="mut">${t('offers')}</h2>
   ${offers.length?offers.map((o,i)=>`<div class="offer ${i===0?'best':''}">
      <div><div class="st">${esc(o.store)}${o.loyalty?' <span class="chip w">App</span>':''}</div><div class="sm">${esc(o.brand?o.brand+' ':'')}${esc(o.product)}</div><div class="xs mut">${esc(o.desc)} · ${o.from} – ${o.to}</div></div>
      <div><div class="pp">${eur(pp(o))}</div><div class="xs mut" style="text-align:right">${o.norm!=null&&o.norm!==o.price?`${eur(o.price)} / ${o.pack}<br>`:(o.pack?`${o.pack}<br>`:'')}${o.refPrice?eur(o.refPrice)+'/'+esc(o.unit):''}</div></div>
    </div>`).join('')+`<p class="xs mut"><a href="${esc(offers[0].url)}" target="_blank" rel="noopener">marktguru ↗</a></p>`:`<p class="status">${t('noOffer')}</p>`}`}`;
  $('#drawer').classList.add('on');
}
function closeDrawer(){$('#drawer').classList.remove('on');openId=null;}
async function saveDrawer(id){
  const it=items.find(i=>i.id===id);const wasUS=it.cat==='commissary';
  const d={name:$('#eN').value,size:$('#eS').value,qty:$('#eA').value,cat:$('#eC').value,price:$('#eP').value===''?null:Number($('#eP').value),staple:$('#eStaple').checked};
  if(!wasUS){d.query=$('#eQ').value;d.online=$('#eO').value===''?null:Number($('#eO').value);d.online_url=$('#eOU').value.trim();if(d.online==null)d.buy_online=false;}
  if(String(d.price)!==String(it.price??''))d.price_est=false;
  try{items=await api('/api/items/'+id,d);closeDrawer();renderList();toast(t('save')+' ✓');
    if(d.cat==='local'){cache=inflate(await api('/api/search',{ids:[id]}));renderList();renderPlan();}}
  catch(e){toast('⚠️ '+e.message);}
}
async function del(id){if(!confirm(t('confirmDel')))return;items=await api('/api/items/'+id,{_delete:true});closeDrawer();renderList();renderPlan();}
async function uncheckAll(){for(const it of items)if(it.checked)await api('/api/items/'+it.id,{checked:false});await load();go('list');}

/* ---------- PLAN ---------- */
function computePlan(){
  const anyChecked=items.some(i=>i.checked);
  const onlineItems=items.filter(i=>i.cat!=='commissary'&&i.buy_online&&i.online!=null&&(!anyChecked||i.checked));
  const sel=items.filter(i=>i.cat!=='commissary'&&!onlineItems.includes(i)&&(!anyChecked||i.checked));
  const usItems=items.filter(i=>i.cat==='commissary'&&(!anyChecked||i.checked));
  const withOffers=sel.filter(it=>cache.results[it.id]&&Object.keys(cache.results[it.id].byStore||{}).some(st=>offerAt(it,st)));
  const noOffer=sel.filter(it=>!withOffers.includes(it));
  const allStores=[...new Set(withOffers.flatMap(it=>Object.keys(cache.results[it.id].byStore).filter(st=>offerAt(it,st))))];
  const closedSoon=allStores.filter(st=>unreachableNow(st));
  const stores=closedSoon.length<allStores.length?allStores.filter(st=>!closedSoon.includes(st)):allStores;
  const priceAt=(it,st)=>{const o=offerAt(it,st);return o?pp(o):null;};
  const evalSet=set=>{let n=0,cost=0,assign={};set.forEach(st=>assign[st]=[]);
    for(const it of withOffers){let b=null,bs=null;for(const st of set){const p=priceAt(it,st);if(p!=null&&(b==null||p<b)){b=p;bs=st;}}if(bs){n++;cost+=b;assign[bs].push({it,p:b});}}
    const got=Object.values(assign).flat();const missing=withOffers.filter(it=>!got.some(x=>x.it===it));
    const rest=[...missing,...noOffer];const restUsual=rest.reduce((a,it)=>a+Number(it.price||0),0);
    const saved=got.reduce((a,x)=>a+(x.it.price?Math.max(0,x.it.price-x.p):0),0);
    const km=tripKm(set),fuel=fuelCost(km);
    return {set,n,cost,assign,missing,restUsual,saved,km,fuel,all:cost+fuel,full:cost+fuel+restUsual,unknown:[...got.map(x=>x.it),...rest].filter(it=>!it.price).length};};
  const better=(a,b)=>!b||a.n>b.n||(a.n===b.n&&a.all<b.all);
  let b1=null,b2=null;
  for(const a of stores){const r=evalSet([a]);if(better(r,b1))b1=r;for(const b of stores){if(b<=a)continue;const r2=evalSet([a,b]);if(better(r2,b2))b2=r2;}}
  return {anyChecked,sel,usItems,withOffers,noOffer,onlineItems,stores,allStores,closedSoon,b1,b2,evalSet};
}
function offerAt(it,st){const r=cache.results[it.id];const o=r&&r.byStore&&r.byStore[st];if(!o)return null;if(it.price&&pp(o)>4*it.price)return null;return o;}   // >4× the usual price = mismatched product (toaster for "Toastbrot")
const chosenKey=()=>'sl_plan_'+(localStorage.getItem('sl_profile')||'home');
function chosenStores(){try{return JSON.parse(localStorage.getItem(chosenKey())||'[]');}catch(e){return [];}}
function pickStore(st){const c=chosenStores();const i=c.indexOf(st);if(i>=0)c.splice(i,1);else c.push(st);localStorage.setItem(chosenKey(),JSON.stringify(c));renderPlan();renderList();}
function pickAuto(){localStorage.removeItem(chosenKey());renderPlan();renderList();}
function currentPlan(){
  const cp=computePlan();const {b1,b2,stores,evalSet}=cp;
  const two=b2&&b1&&(b2.n>b1.n||b2.full<b1.full);const auto=two?b2:b1, autoAlt=two?b1:b2;
  const chosen=chosenStores().filter(st=>cp.allStores.includes(st));
  if(chosen.length){const main=evalSet(chosen);const same=auto&&[...auto.set].sort().join()===[...chosen].sort().join();return {...cp,main,alt:same?autoAlt:auto,chosen,auto};}
  return {...cp,main:auto,alt:autoAlt,chosen:[],auto};
}
/* "Jetzt einkaufen" vs "Vorausplanen": default = now on Mon–Sat 07:00–21:00, planning ahead on Sundays / at night. User override is kept for the day. */
function planMode(){const k='sl_mode_'+new Date().toDateString();const o=sessionStorage.getItem(k);if(o)return o;const d=new Date();return (d.getDay()>=1&&d.getDay()<=6&&d.getHours()>=7&&d.getHours()<21)?'now':'ahead';}
function setPlanMode(m){sessionStorage.setItem('sl_mode_'+new Date().toDateString(),m);renderPlan();renderList();}
function unreachableNow(st){   // "now" mode only: closed today, already shut, or closing before arrival + 30 min
  const h=(F().hours||{})[st];const now=new Date();if(!h||planMode()!=='now')return false;if(h.text==='geschlossen')return true;
  const arrive=now.getTime()+(kmOf(st)/50*60+30)*60000;
  if(h.open&&h.closes){const [hh,mm]=h.closes.split(':').map(Number);const c=new Date();c.setHours(hh,mm,0,0);return arrive>c.getTime();}
  return !h.open&&!h.opens;   // was open today, now shut
}
function hoursTag(st){const h=(F().hours||{})[st];if(!h)return '';if(!h.open&&h.text==='geschlossen')return `<span class="xs warn">· ${t('closedToday')}</span>`;if(h.open&&h.closes)return `<span class="xs mut">· ${t('closesAt')} ${h.closes}</span>`;if(!h.open&&h.opens)return `<span class="xs mut">· ${t('opensAt')} ${h.opens}</span>`;return h.open?'':`<span class="xs warn">· ${t('closedToday')}</span>`;}
function renderPlan(){
  const P=$('#plan');
  if(!cache.updated){P.innerHTML=`<div class="empty">${t('noSearch')}</div>`;return;}
  const {anyChecked,sel,usItems,withOffers,noOffer,onlineItems,b1,b2,stores,allStores,closedSoon,main,alt,chosen,auto}=currentPlan();
  if(!sel.length&&!usItems.length&&!onlineItems.length){P.innerHTML=`<div class="empty">${t('noneChecked')}</div>`;return;}
  const usTotal=usItems.reduce((a,i)=>a+Number(i.price||0),0);
  const storeBlock=r=>r.set.map(st=>`<div class="pick"><div class="st"><span>${esc(st)} <span class="xs mut" style="font-weight:400">${esc(townOf(st))}</span> ${hoursTag(st)}</span><span>${eur(r.assign[st].reduce((a,x)=>a+x.p,0))}</span></div><div class="ls">${r.assign[st].map(x=>`${esc(x.it.name)} <span class="xs">${eur(x.p)}</span>`).join(' · ')||'–'}</div></div>`).join('');
  const usualOf=it=>usualStore[it.name.toLowerCase()];
  const restBlock=r=>(r.missing.length?`<div class="pick"><div class="st warn"><span>${t('elsewhere')}</span></div><div class="ls">${r.missing.map(it=>{const o=Object.entries(cache.results[it.id].byStore).sort((a,b)=>pp(a[1])-pp(b[1]))[0];return `${esc(it.name)} <span class="xs">${eur(pp(o[1]))} @ ${esc(o[0])}</span>`;}).join(' · ')}</div></div>`:'')+
    (noOffer.length?`<div class="pick"><div class="st mut"><span>${t('notOnOffer')}</span></div><div class="ls">${noOffer.map(i=>esc(i.name)+(i.price?` <span class="xs">${eur(i.price)}</span>`:'')+(usualOf(i)?` <span class="xs mut">(${t('usuallyAt')} ${esc(usualOf(i))})</span>`:'')).join(' · ')}</div></div>`:'')+
    (usItems.length?`<div class="pick"><div class="st" style="color:var(--us)"><span>${t('commissary')}</span><span>${usTotal?usd(usTotal):''}</span></div><div class="ls">${usItems.map(i=>esc(i.name)+(i.price?` <span class="xs">${usd(i.price)}</span>`:'')).join(' · ')}</div></div>`:'');
  let html='';
  if(allStores.length){const sortedStores=[...allStores].sort((a,b)=>kmOf(a)-kmOf(b)||a.localeCompare(b));
    const pm=planMode();const haveHours=Object.keys(F().hours||{}).length>0;
    const dot=st=>{const h=(F().hours||{})[st];if(!h)return '';const cls=h.open?'ok':(h.text==='geschlossen'||!h.opens?'off':'soon');return `<i class="dot ${cls}"></i>`;};
    html+=`<div class="ctl">
      <div class="ctl-row"><div class="cap">${t('when')}</div>
        <div class="segw" role="radiogroup"><button type="button" class="${pm==='now'?'on':''}" onclick="setPlanMode('now')" aria-pressed="${pm==='now'}">${t('modeNow')}</button><button type="button" class="${pm==='ahead'?'on':''}" onclick="setPlanMode('ahead')" aria-pressed="${pm==='ahead'}">${t('modeAhead')}</button></div>
        <div class="hint">${pm==='now'?(haveHours?t('modeNowHint'):t('noHoursYet')):t('modeAheadHint')}</div></div>
      <div class="ctl-row"><div class="cap">${t('goingTo')}<span class="capr">${chosen.length?`${chosen.length} ${t('chosenN')}`:t('autoPlan')}</span></div>
        <div class="chips"><button type="button" class="chipx auto ${chosen.length?'':'on'}" onclick="pickAuto()"><svg class="ic"><use href="#i-check"/></svg>${t('autoPlan')}</button>${sortedStores.map(st=>`<button type="button" class="chipx ${chosen.includes(st)?'on':''} ${closedSoon.includes(st)?'dim':''}" onclick="pickStore(${JSON.stringify(st).replace(/"/g,'&quot;')})" aria-pressed="${chosen.includes(st)}">${dot(st)}<span class="n">${esc(st)}</span><span class="tw">${esc(townOf(st))}</span></button>`).join('')}</div></div>
    </div>`;}
  if(main){
    html+=`<div class="hero"><div class="t">${chosen.length?t('yourPick'):(main.set.length>1?t('bestTwo'):t('bestOne'))}</div><div class="big">${main.set.map(esc).join(' + ')}</div>
      <div class="ln">${t('covers')} ${main.n} ${t('of')} ${withOffers.length} ${t('items')} · ${t('goods')} ${eur(main.cost+main.restUsual)}${main.unknown?` (${main.unknown}× ?)`:''} · ${t('drive')} ${main.km.toFixed(0)} km ${dieselPrice()?eur(main.fuel):''}</div>
      <div class="ln b" style="margin-top:6px;font-size:1.067rem">${t('total')} ${t('incl')}: ${eur(main.full)}${main.saved?` · ${t('saving')} ${eur(main.saved)}`:''}</div>${chosen.length&&auto&&alt===auto&&auto.full<main.full-0.01?`<div class="ln" style="margin-top:4px;opacity:.85">${t('bestAuto')} ${auto.set.map(esc).join(' + ')} (−${eur(main.full-auto.full)})</div>`:''}</div>`;
    html+=`<button class="btn" style="width:100%;margin:0 0 10px;padding:14px;font-size:1.067rem" onclick="shopStart()"><svg class="ic" style="width:18px;height:18px;vertical-align:-3px;margin-right:6px"><use href="#i-check"/></svg>${t('shopStart')}</button>`;
    html+=`<button class="btn g" style="width:100%;margin:0 0 10px;padding:12px" onclick="routePlan(${JSON.stringify(main.set).replace(/"/g,'&quot;')})"><span style="display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">🗺 ${t('route')}${main.set.length>1?` <span class="xs" style="font-weight:400">· ${main.set.map(esc).join(' → ')}</span>`:''}</span></button><div id="routeBox"></div><div id="planShops"></div>`;
    html+=`<div class="card">${storeBlock(main)}${restBlock(main)}</div>`;
    html+=onlineBlock(main,sel,onlineItems);
    if(alt){const diff=alt.full-main.full;
      html+=`<div class="sec" onclick="toggleFold(this)"><h3>${t('alt')}: ${alt.set.map(esc).join(' + ')} · ${eur(alt.full)} <span class="${diff>0?'mut':'warn'}">(${diff>0?'+':''}${eur(diff)})</span></h3><svg class="ic chev"><use href="#i-chev"/></svg></div>
      <div class="fold"><div class="card">${storeBlock(alt)}${restBlock(alt)}</div></div>`;
      if(b2&&b1&&dieselPrice()){const d=b1.full-b2.full;html+=`<p class="status b ${d>0?'acc':'warn'}" style="text-align:center">${d>0?'✓ '+t('worth'):'✗ '+t('notWorth')} (${d>0?'−':'+'}${eur(Math.abs(d))})</p>`;}
    }
  } else html+=`<div class="card">${restBlock({set:[],assign:{},missing:[]})}</div>`;
  if(closedSoon.length&&!chosen.length)html+=`<p class="status warn" style="text-align:center">⏰ ${t('closedSoonNote')}: ${closedSoon.map(esc).join(', ')}</p>`;
  html+=`<p class="status" style="text-align:center">${F().consumption} l/100 km · ${dieselPrice()?`${fuelName()} ${Number(dieselPrice()).toLocaleString('de-DE',{minimumFractionDigits:3})} €/l`:'–'} · <a href="#" onclick="go('set');return false" class="acc">${t('fuel')} ↗</a></p>`;
  html+=renderHistory();
  if(!main)html+=onlineBlock(null,sel,onlineItems);
  P.innerHTML=html;renderPlanShops();
}

/* ---------- DEALS (local offer catalog) ---------- */
const deals={loaded:false,store:'',grp:'',last:null,sheet:null,offset:0,total:0,busy:false,timer:null,poll:null};
function dealsInput(){clearTimeout(deals.timer);$('#dqX').style.display=$('#dq').value?'':'none';deals.timer=setTimeout(()=>dealsLoad(true),300);}
const GROUPS={fruit:['Obst & Gemüse','Fruit & veg','🥦'],meat:['Fleisch, Wurst & Fisch','Meat & fish','🥩'],dairy:['Molkerei & Eier','Dairy & eggs','🧀'],bakery:['Brot & Backen','Bread & baking','🍞'],pantry:['Vorrat & Fertiggerichte','Pantry & ready meals','🥫'],frozen:['Tiefkühl','Frozen','🧊'],sweets:['Süßes & Snacks','Sweets & snacks','🍫'],drinks:['Getränke','Drinks','🥤'],alcohol:['Wein, Bier & Spirituosen','Alcohol','🍷'],drug:['Drogerie & Kosmetik','Health & beauty','🧴'],baby:['Baby','Baby','🍼'],house:['Haushalt & Küche','Household & kitchen','🧹'],furniture:['Möbel & Wohnen','Furniture & home','🛋️'],toys:['Spielzeug','Toys','🧸'],fashion:['Kleidung & Schuhe','Clothing & shoes','👕'],tech:['Elektronik','Electronics','📱'],diy:['Baumarkt & Garten','DIY & garden','🔧'],pets:['Tierbedarf','Pets','🐾'],leisure:['Sport, Freizeit & Auto','Sport, leisure & car','⚽'],season:['Saison & Geschenke','Seasonal & gifts','🎁'],other:['Sonstiges','Other','📦']};
const gLabel=g=>GROUPS[g]?GROUPS[g][2]+' '+GROUPS[g][lang==='de'?0:1]:g;
function dealsReset(){deals.grp='';deals.store='';$('#dcat').value='';closeSheet();dealsLoad(true);}
function renderFbar(r){
  const cat=$('#dcat').value;
  $('#fbCat').innerHTML=`<span class="n">${cat?esc(cat):deals.grp?gLabel(deals.grp):(lang==='de'?'Alle Kategorien':'All categories')}</span>${(deals.grp||cat)?`<span class="x" onclick="event.stopPropagation();deals.grp='';$('#dcat').value='';dealsLoad(true)">×</span>`:'<span class="v">▾</span>'}`;
  $('#fbCat').classList.toggle('on',!!(deals.grp||cat));
  $('#fbStore').innerHTML=`<span class="n">${deals.store?esc(deals.store):t('allStores')}</span>${deals.store?`<span class="x" onclick="event.stopPropagation();deals.store='';dealsLoad(true)">×</span>`:'<span class="v">▾</span>'}`;
  $('#fbStore').classList.toggle('on',!!deals.store);
}
function openSheet(kind){deals.sheet=kind;renderSheet();$('#fsheet').classList.add('on');}
function closeSheet(){deals.sheet=null;$('#fsheet').classList.remove('on');}
function renderSheet(){
  const r=deals.last;if(!r)return;const b=$('#fsheetBody');const cat=$('#dcat').value;
  if(deals.sheet==='store'){
    const all=r.stores.reduce((a,x)=>a+x[1],0);
    b.innerHTML=`<h3 class="sh">${lang==='de'?'Laden':'Store'}</h3><div class="fgrid"><button type="button" class="fcell ${deals.store?'':'on'}" onclick="dealsPickStore('')"><b>${t('allStores')}</b><span>${all}</span></button>${r.stores.map(([s,n])=>`<button type="button" class="fcell ${deals.store===s?'on':''}" onclick="dealsPickStore(${JSON.stringify(s).replace(/"/g,'&quot;')})"><b>${esc(s)}</b><span>${n}</span></button>`).join('')}</div>`;
  }else{
    const all=r.groups.reduce((a,x)=>a+x[1],0);
    b.innerHTML=`<h3 class="sh">${lang==='de'?'Kategorie':'Category'}</h3><div class="fgrid"><button type="button" class="fcell ${deals.grp?'':'on'}" onclick="dealsPickGroup('')"><b>${lang==='de'?'Alles':'Everything'}</b><span>${all}</span></button>${r.groups.map(([g,n])=>`<button type="button" class="fcell ${deals.grp===g?'on':''}" data-g="${esc(g)}" onclick="dealsPickGroup(this.dataset.g)"><b>${gLabel(g)}</b><span>${n}</span></button>`).join('')}</div>`+
      (deals.grp&&r.cats.length>1?`<h3 class="sh" style="margin-top:14px">${gLabel(deals.grp)} · ${lang==='de'?'genauer':'narrow down'}</h3><div class="chips"><button type="button" class="chipx ${cat?'':'on'}" onclick="dealsPickCat('')">${lang==='de'?'Alle':'All'}</button>${r.cats.map(([c,n])=>`<button type="button" class="chipx ${cat===c?'on':''}" onclick="dealsPickCat(${JSON.stringify(c).replace(/"/g,'&quot;')})"><span class="n">${esc(c)}</span><span class="tw">${n}</span></button>`).join('')}</div>`:'')+
      `<button class="btn g" style="width:100%;margin-top:14px" onclick="closeSheet()">${lang==='de'?'Fertig':'Done'}</button>`;
  }
}
function dealsPickStore(s){deals.store=s;closeSheet();dealsLoad(true);}
function dealsPickGroup(g){deals.grp=g;$('#dcat').value='';if(!g)closeSheet();dealsLoad(true);}
function dealsPickCat(c){const sel=$('#dcat');if(![...sel.options].some(o=>o.value===c))sel.add(new Option(c,c));sel.value=c;closeSheet();dealsLoad(true);}
async function dealsLoad(reset){
  if(deals.busy){deals.pending=true;return;}deals.busy=true;deals.pending=false;if(reset){deals.offset=0;}
  const q=$('#dq').value.trim(),cat=$('#dcat').value,sort=$('#dsort').value;
  let r;try{r=await api(`/api/catalog?q=${encodeURIComponent(q)}&store=${encodeURIComponent(deals.store)}&grp=${deals.grp}&cat=${encodeURIComponent(cat)}&sort=${sort}&offset=${deals.offset}&limit=60&_=${Date.now()}`);}
  catch(e){$('#dealsInfo').textContent='⚠️ '+e.message;deals.busy=false;deals.pending=false;return;}
  deals.loaded=true;deals.total=r.total;deals.last=r;renderFbar(r);if(deals.sheet)renderSheet();
  {const sel=$('#dcat');const cur=sel.value;sel.innerHTML='<option value=""></option>'+r.cats.map(([c])=>`<option value="${esc(c)}">${esc(c)}</option>`).join('');if([...sel.options].some(o=>o.value===cur))sel.value=cur;}
  const upd=r.updated?` · ${t('dealsUpdated')} ${r.updated.slice(8,10)}.${r.updated.slice(5,7)}. ${r.updated.slice(11,16)}`:'';
  const prog=Object.entries(r.progress||{}).map(([z,p])=>`${z} ${p}`).join(', ');const pend=(r.zips||[]).filter(m=>!m.updated&&!(r.progress||{})[m.zip]).map(m=>m.zip);
  const bmsg=r.building?`<br><span class="xs mut">⏳ ${lang==='de'?'Angebote werden geladen':'Loading deals'}${prog?` – PLZ ${prog}`:''}${pend.length?` · ${lang==='de'?'wartet':'queued'}: ${pend.join(', ')}`:''}</span>`:'';
  const errs=Object.entries(r.errors||{});const emsg=errs.length?`<br><span class="xs warn">⚠️ ${errs.map(([z,e])=>`${z}: ${esc(e)}`).join(' · ')} <button class="lnk" onclick="api('/api/catalog/refresh',{}).then(()=>{toast('⏳');setTimeout(()=>dealsLoad(true),3000)}).catch(e=>toast('⚠️ '+e.message))">${lang==='de'?'erneut':'retry'}</button></span>`:'';
  deals.marks=r.marks||deals.marks;const nh=((r.marks||{}).hidden||[]).length;const hmsg=nh?` · <button class="lnk" onclick="dealsUnhideAll()">${t('dealShowHidden').replace('{n}',nh)}</button>`:'';
  $('#dealsInfo').innerHTML=(r.total?`${t('dealsN').replace('{n}',r.total.toLocaleString('de-DE'))}${upd}${hmsg}<br><span class="xs mut">${t('dealSwipeHint')}</span>`:(r.building||!r.updated?t('dealsBuilding'):t('dealsEmpty')+((deals.grp||deals.store||$('#dcat').value)?` <button class="lnk" onclick="dealsReset()">${t('dealsResetF')}</button>`:'')))+bmsg+emsg;
  const html=r.results.map(dealCard).join('');
  if(reset)$('#deals').innerHTML=html;else $('#deals').insertAdjacentHTML('beforeend',html);
  deals.offset+=r.results.length;
  $('#dealsMore').innerHTML=deals.offset<r.total?`<button class="btn g" onclick="dealsLoad(false)">${t('dealsMore')} (${(r.total-deals.offset).toLocaleString('de-DE')})</button>`:'';
  deals.busy=false;
  if(deals.pending){deals.pending=false;return dealsLoad(true);}
  clearTimeout(deals.poll);if(r.building||(!r.updated&&!r.total))deals.poll=setTimeout(()=>{if(document.querySelector('#pane-deals').classList.contains('on'))dealsLoad(true);},15000);
}
function dealCard(o){
  const today=new Date().toISOString().slice(0,10);const future=o.from&&o.from>today;
  const d=s=>s?s.slice(8,10)+'.'+s.slice(5,7)+'.':'';
  const img=o.img?`<img class="dimg" loading="lazy" src="${o.imgUrl||`https://mg2de.b-cdn.net/api/v1/offers/${o.id}/images/default/0/small.jpg`}" alt="" onerror="this.style.visibility='hidden'">`:`<div class="dimg"></div>`;
  return `<div class="sw dsw"><div class="swbg"><span class="l">📌 ${o.pinned?t('dealUnpinned'):t('dealPin')}</span><span class="r">${t('dealHide')} ✕</span></div><div class="deal${o.pinned?' pinned':''}" data-oid="${esc(o.id)}" data-pinned="${o.pinned?1:0}">${img}<div class="dbody"><div class="dstore">${o.pinned?'📌 ':''}${esc(o.store)}${o.grp&&!deals.grp?` <span class="xs mut" style="font-weight:500;text-transform:none;letter-spacing:0">${GROUPS[o.grp]?GROUPS[o.grp][2]:''}</span>`:''}${o.loyalty?' <span class="chip w">App</span>':''}${future?` <span class="chip">${t('dealsFrom')} ${d(o.from)}</span>`:(o.to?` <span class="xs mut">${t('dealsUntil')} ${d(o.to)}</span>`:'')}</div>
    <div class="dname">${esc(o.brand&&!o.product.toLowerCase().includes(o.brand.toLowerCase())?o.brand+' ':'')}${esc(o.product)}</div><div class="xs mut dmeta">${[o.desc,o.pack,o.refPrice&&o.unit&&o.volume!==1?`${eur(o.refPrice)}/${o.unit}`:''].filter((x,i,a)=>x&&a.indexOf(x)===i&&!(i===0&&o.pack&&x.replace(/\s/g,'')===o.pack.replace(/\s/g,''))).map(esc).join(' · ')}</div></div>
    <div class="dprice"><div class="p">${eur(o.price)}</div>${o.oldPrice&&o.oldPrice>o.price?`<div class="old"><s>${eur(o.oldPrice)}</s> <b>−${o.disc}%</b></div>`:''}<button class="dadd" onclick="dealAdd(${JSON.stringify((o.brand&&!o.product.toLowerCase().includes(o.brand.toLowerCase())?o.brand+' ':'')+o.product).replace(/"/g,'&quot;')},${JSON.stringify(o.pack||'').replace(/"/g,'&quot;')},${JSON.stringify(o.product).replace(/"/g,'&quot;')})" aria-label="${t('toList')}">+</button></div></div></div>`;
}
async function dealMark(oid,action){if(navigator.vibrate)navigator.vibrate(10);try{const r=await apiPost('/api/deals/mark',{id:oid,action});deals.marks=r.marks;const e=$('#toast');
  if(action==='hide'){e.innerHTML=`${t('dealHidden')}<button class="u" data-id="${esc(oid)}" onclick="dealMark(this.dataset.id,'unhide')">${t('undo')}</button>`;e.classList.add('on');clearTimeout(e._t);e._t=setTimeout(()=>e.classList.remove('on'),5000);}
  else toast(action==='pin'?'📌 '+t('dealPinned'):action==='unpin'?t('dealUnpinned'):'✓');
  dealsLoad(true);}catch(e){toast('⚠️ '+e.message);}}
async function dealsUnhideAll(){for(const id of (deals.marks&&deals.marks.hidden)||[])await apiPost('/api/deals/mark',{id,action:'unhide'});dealsLoad(true);}
async function dealAdd(name,size,query){try{items=await api('/api/items',{name:name.slice(0,60),cat:'local',size,qty:'',query:query.slice(0,60)});renderList();toast(`+ ${name} · ${t('dealsAdded')}`);const nid=Math.max(...items.map(i=>i.id));api('/api/search',{ids:[nid]}).then(c=>{cache=inflate(c);renderList();renderPlan();}).catch(()=>{});}catch(e){toast('⚠️ '+e.message);}}
/* radius setting */
const SOURCES={norma:['NORMA','norma-online.de · bundesweite Wochenangebote','norma-online.de · nationwide weekly deals'],action:['Action','action.com · Wochenangebote Mi–Di (bundesweit)','action.com · weekly deals Wed–Tue (nationwide)'],globus_baumarkt:['Globus Baumarkt','globus-baumarkt.de · „Aus unserer Werbung“ (bundesweit)','globus-baumarkt.de · current ads (nationwide)'],expert:['expert','expert.de · Angebote deiner Filiale (Kürzel unten eintragen)','expert.de · your branch\'s offers (enter the slug below)']};
function renderSources(){const box=$('#srcList');if(!box)return;const st=meta.sources||{};box.innerHTML=`<div class="chips" style="margin-top:6px">${Object.entries(SOURCES).map(([k,[n,de,en]])=>`<button type="button" class="chipx ${st[k]!==false?'on':''}" aria-pressed="${st[k]!==false}" title="${esc(lang==='de'?de:en)}" data-k="${esc(k)}" data-on="${st[k]===false?1:0}" onclick="setSource(this.dataset.k,this.dataset.on==='1')">${n}</button>`).join('')}</div>`+`<div class="kv" style="margin-top:6px"><span class="xs mut">${t('expertBranch')}</span><span style="display:flex;gap:6px;align-items:center"><input id="expertBranch" maxlength="40" placeholder="wittlich" value="${esc(meta.expertBranch||'')}" style="width:8em"><button class="btn g s" onclick="saveExpertBranch()">OK</button></span></div>`;}
async function saveExpertBranch(){try{await api('/api/settings',{expert_branch:$('#expertBranch').value.trim()});meta=await api('/api/meta');toast('✓');}catch(e){toast('⚠️ '+e.message);}}
async function setHome(){const v=$('#zips').value.trim();if(!/^\d{5}(\s*,\s*\d{5}){0,7}$/.test(v)){toast(t('zipBad'));return;}try{await api('/api/settings',{home_zips:v});meta=await api('/api/meta');renderAll();runSearch();toast('✓ '+t('homeIs')+' '+v);}catch(e){toast('⚠️ '+e.message);}}
async function saveExtraZips(){try{await api('/api/settings',{extra_zips:$('#extraZips').value});meta=await api('/api/meta');renderSettings();deals.loaded=false;toast('✓');}catch(e){toast('⚠️ '+e.message);}}
function renderStores(){const box=$('#storeList');if(!box)return;const L=meta.storeList||[];$('#storesCount').textContent=L.length?`${L.filter(x=>x.enabled).length}/${L.length}`:'';
  if(!L.length){box.innerHTML=`<p class="status">${t('storesNone')}</p>`;return;}
  const sorted=[...L].sort((a,b)=>(b.enabled-a.enabled)||(b.n-a.n)||a.name.localeCompare(b.name));
  box.innerHTML=`<div class="chips" style="margin-top:6px">${sorted.map(x=>`<button type="button" class="chipx ${x.enabled?'on':''}" style="${x.enabled?'':'opacity:.6'}" aria-pressed="${x.enabled}" title="${x.n?`${x.n} · ${esc(x.src)}${x.zips.length?' · '+x.zips.join(', '):''}`:t('noOffersWeek')}" onclick="setStore(${JSON.stringify(x.name).replace(/"/g,'&quot;')},${!x.enabled})"><span class="n">${esc(x.name)}</span><span class="tw">${x.n?x.n.toLocaleString('de-DE'):'–'}</span></button>`).join('')}</div>`;}
async function setStore(name,on){try{await api('/api/settings',{store:name,enabled:on});meta=await api('/api/meta');renderStores();deals.loaded=false;cache=await api('/api/results').catch(()=>cache);renderAll();toast(on?'✓ '+name:name+' '+t('storesOff'));}catch(e){toast('⚠️ '+e.message);}}
async function setSource(k,v){try{await api('/api/settings',{sources:{[k]:v}});meta=await api('/api/meta');deals.loaded=false;toast('✓');}catch(e){toast('⚠️ '+e.message);}}
async function setRadius(km){try{await api('/api/settings',{radius:km});toast(km?t('radiusBuilding'):'✓');meta=await api('/api/meta');renderSettings();deals.loaded=false;}catch(e){toast('⚠️ '+e.message);}}
async function renderRadius(){
  document.querySelectorAll('#radiusSeg button').forEach(b=>b.classList.toggle('on',+b.dataset.km===(meta.radius||0)));
  const box=$('#radiusInfo');if(!box)return;
  if(!meta.radius){box.textContent=t('radiusNone');return;}
  try{const r=await api('/api/catalog?limit=1&_='+Date.now());const rs=r.radiusSet;
    if(!rs){box.innerHTML=`⏳ ${t('radiusBuilding')}`;setTimeout(renderRadius,15000);return;}
    const n=rs.kept.reduce((a,k)=>a+k.new_stores.length,0);
    box.innerHTML=`${t('radiusFound').replace('{n}',n).replace('{z}',rs.kept.length)} ${rs.kept.map(k=>`<b>${esc(k.place)}</b> (${k.km} km: ${k.new_stores.map(esc).join(', ')})`).join(' · ')||'–'}<br><span class="xs mut">${rs.stores.length} ${t('radiusStores')}: ${rs.stores.map(esc).join(', ')}</span>`;
  }catch(e){box.textContent='';}
}

/* ---------- ROUTE ---------- */
let routeTries=0;
async function routePlan(stores,retry){
  const box=$('#routeBox');if(!box)return;
  if(!retry){stores=stores.concat(routeExtra().filter(x=>!stores.includes(x))).slice(0,6);routeTries=0;box.innerHTML=`<div class="card"><div class="status">${t('routeBuilding')}</div></div>`;}
  let r;try{r=await api('/api/route?stores='+encodeURIComponent(stores.join(','))+'&_='+Date.now());}catch(e){box.innerHTML=`<div class="card"><div class="status warn">${esc(e.message||e)}</div></div>`;return;}
  if(r.building){if(routeTries++<12)setTimeout(()=>routePlan(stores,true),5000);else box.innerHTML=`<div class="card"><div class="status warn">${t('routeNone')}</div></div>`;return;}
  if(!r.stops.length){box.innerHTML=`<div class="card"><div class="status warn">${t('routeNone')}</div></div>`;return;}
  const home=esc(r.place||t('routeHome'));
  const rows=[`<div class="pick"><div class="st mut"><span>🏠 ${home}</span></div></div>`,
    ...r.stops.map((st,i)=>{const h=st.hours;const hh=h?(h.text==='geschlossen'?`<span class="warn">${t('closedToday')}</span>`:`${h.text}${h.open&&h.closes?'':h.opens?'':` · <span class="warn">${t('closedNow')}</span>`}`):'';return `<div class="pick"><div class="st"><span>${i+1}. ${esc(st.store)} <span class="xs mut" style="font-weight:400">${esc(st.town)}</span></span><span class="xs mut">+${st.km.toLocaleString('de-DE')} km</span></div>${hh?`<div class="ls">🕒 ${hh}</div>`:''}</div>`;}),
    `<div class="pick"><div class="st mut"><span>🏠 ${t('routeBack')}</span><span class="xs">+${r.back_km.toLocaleString('de-DE')} km</span></div></div>`].join('');
  box.innerHTML=`<div class="card"><div class="st b" style="margin-bottom:6px;gap:8px"><span>${t('routeTitle')}</span><span>${r.estimated?'≈ ':''}${r.km.toLocaleString('de-DE')} km · ${r.minutes} min${dieselPrice()?` · ${eur(r.km/100*F().consumption*dieselPrice())}`:''}</span></div>${rows}
    ${r.unknown.length?`<div class="xs warn" style="margin-top:6px">${r.unknown.map(esc).join(', ')}: ${t('routeUnknown')}</div>`:''}
    <div style="display:flex;gap:8px;margin-top:10px"><a class="btn" style="flex:1;text-align:center;text-decoration:none" href="${r.google}" target="_blank" rel="noopener">${t('routeOpen')}</a>${/iPhone|iPad|Macintosh/.test(navigator.userAgent)?`<a class="btn g" style="flex:1;text-align:center;text-decoration:none" href="${r.apple}" target="_blank" rel="noopener">${t('routeApple')}</a>`:''}</div>
    <div class="xs mut" style="margin-top:8px">${t('routeNote')}</div></div>`;
}

/* ---------- ONLINE PRICE COMPARISON (manual Idealo/Geizhals price per item) ---------- */
function localPriceOf(it,main){if(main)for(const st of main.set){const x=(main.assign[st]||[]).find(a=>a.it.id===it.id);if(x)return {p:x.p,src:st};}
  const b=best(it.id);if(b)return {p:pp(b),src:b.store};return it.price?{p:Number(it.price),src:t('usual')}:null;}
function onlineBlock(main,sel,onlineItems){
  const cand=sel.filter(it=>it.online!=null&&!it.buy_online).map(it=>{const l=localPriceOf(it,main);return {it,l,diff:l?l.p-it.online:null};}).filter(x=>x.diff!=null&&x.diff>0.005);
  const link=it=>it.online_url?`<a class="chip" href="${esc(it.online_url)}" target="_blank" rel="noopener noreferrer">Link ↗</a>`:'';
  let h='';
  if(cand.length)h+=`<div class="card"><div class="st b" style="margin-bottom:4px"><span>🛒 ${t('onlineTitle')}</span></div>${cand.map(({it,l,diff})=>`<div class="pick"><div class="st"><span>${esc(it.name)}</span><span>${eur(it.online)} <span class="xs mut" style="font-weight:400">${t('onlineVs')} ${eur(l.p)} · ${esc(l.src)}</span></span></div><div class="ls" style="display:flex;justify-content:space-between;align-items:center"><span class="acc b">−${eur(diff)}</span><span style="display:flex;gap:6px">${link(it)}<button type="button" class="chip" onclick="setBuyOnline(${it.id},true)">${t('onlineBuy')}</button></span></div></div>`).join('')}</div>`;
  if(onlineItems.length){const sum=onlineItems.reduce((a,it)=>a+Number(it.online),0);
    h+=`<div class="card"><div class="st b" style="margin-bottom:4px"><span>📦 ${t('onlineOrder')}</span><span>${t('onlineSum')} ${eur(sum)}</span></div>${onlineItems.map(it=>`<div class="pick"><div class="st"><span>${esc(it.name)}</span><span>${eur(it.online)}</span></div><div class="ls" style="display:flex;justify-content:flex-end;gap:6px">${link(it)}<button type="button" class="chip" onclick="setBuyOnline(${it.id},false)">${t('onlineBack')}</button></div></div>`).join('')}</div>`;}
  return h;}
async function setBuyOnline(id,on){try{items=await api('/api/items/'+id,{buy_online:on});renderPlan();renderList();}catch(e){toast('⚠️ '+e.message);}}

/* ---------- OWN SHOPS (no leaflet feed) ---------- */
let shops={shops:[],cats:[],suggestions:[]};
const catName=c=>t('cat'+c.charAt(0).toUpperCase()+c.slice(1));
const CAT_ICON={schuhe:'👟',elektronik:'🔌',kleidung:'👕',metzger:'🥩',baecker:'🥖',hofladen:'🧺',apotheke:'💊',baumarkt:'🔧',sonstiges:'🏪'};
async function loadShops(){try{shops=await api('/api/shops');}catch(e){shops={shops:[],cats:[],suggestions:[]};}renderShops();renderPlanShops();}
function shopHours(x){const h=x.today;if(!h)return x.hours?esc(x.hours):'';if(h.text==='geschlossen')return `<span class="warn">${t('shClosedToday')}</span>`;return `${esc(h.text)} · ${h.open?`<span style="color:var(--ok,#2a7)">${t('shOpen')}</span>`:`<span class="warn">${t('shClosedNow')}</span>`}`;}
function renderShops(){const box=$('#shopList');if(!box)return;const L=shops.shops||[];
  let h=L.length?L.map(x=>`<div class="kv" style="margin-top:6px;align-items:flex-start"><span><b>${CAT_ICON[x.cat]||'🏪'} ${esc(x.name)}</b> <span class="xs mut">${esc(x.town||'')}${x.km!=null?` · ${x.km.toLocaleString('de-DE')} km`:''}</span><br><span class="xs mut">${shopHours(x)}${x.lat==null?` · <span class="warn">${t('shNoGeo')}</span>`:x.approx?` · ${t('shApprox')}`:''}</span></span><button type="button" class="btn g s" data-id="${esc(x.id)}" onclick="openShopForm(this.dataset.id)">✎</button></div>`).join(''):`<p class="status">${t('shNone')}</p>`;
  h+=`<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px"><button type="button" class="btn s" onclick="openShopForm()">+ ${t('shAdd')}</button>${(shops.suggestions||[]).length?`<button type="button" class="btn g s" style="white-space:normal;text-align:left" onclick="shopSuggest()">${t('shSuggest')}</button>`:''}</div>`;
  box.innerHTML=h;}
function renderPlanShops(){const box=$('#planShops');if(!box)return;const L=shops.shops||[];if(!L.length){box.innerHTML='';return;}
  const stops=routeExtra();
  box.innerHTML=`<div class="card"><div class="st b" style="margin-bottom:4px"><span>${t('shPlanTitle')}</span><span class="xs mut" style="font-weight:400">${t('shInRoute')}</span></div>${L.map(x=>`<div class="pick"><div class="st"><span>${CAT_ICON[x.cat]||'🏪'} ${esc(x.name)} <span class="xs mut" style="font-weight:400">${esc(x.town||'')}</span></span><span style="display:flex;gap:6px;align-items:center">${x.url?`<a class="xs" href="${esc(x.url)}" target="_blank" rel="noopener">${t('shProspekt')}</a>`:''}${x.lat!=null?`<label class="switch"><input type="checkbox" ${stops.includes(x.name)?'checked':''} onchange="toggleRouteExtra(${JSON.stringify(x.name).replace(/"/g,'&quot;')},this.checked)"><span></span></label>`:''}</span></div><div class="ls">🕒 ${shopHours(x)||'–'}${x.note?` · <span class="mut">${esc(x.note)}</span>`:''}</div></div>`).join('')}</div>`;}
function routeExtra(){try{return JSON.parse(localStorage.getItem('sl_route_extra')||'[]');}catch(e){return [];}}
function toggleRouteExtra(n,on){let l=routeExtra().filter(x=>x!==n);if(on)l.push(n);localStorage.setItem('sl_route_extra',JSON.stringify(l.slice(-3)));renderPlanShops();}
function openShopForm(id){const x=id?(shops.shops||[]).find(s=>s.id===id):null;$('#shId').value=x?x.id:'';$('#shTitle').textContent=x?t('shEdit'):t('shAdd');
  $('#shCatSel').innerHTML=(shops.cats||['sonstiges']).map(c=>`<option value="${c}" ${x&&x.cat===c?'selected':''}>${CAT_ICON[c]||''} ${catName(c)}</option>`).join('');
  for(const k of ['name','town','address','hours','url','phone','note'])$('#sh_'+k).value=x?(x[k]||''):'';$('#shDelBtn').style.display=x?'':'none';
  $('#ssheet').classList.add('on');setTimeout(()=>$('#sh_name').focus(),50);}
function closeShopForm(){$('#ssheet').classList.remove('on');}
async function saveShopForm(ev){ev.preventDefault();const id=$('#shId').value;const shop={cat:$('#shCatSel').value};for(const k of ['name','town','address','hours','url','phone','note'])shop[k]=$('#sh_'+k).value.trim();
  const b=$('#shSaveBtn');b.disabled=true;
  try{await apiPost('/api/shops',id?{action:'update',id,shop}:{action:'add',shop});closeShopForm();toast('✓ '+t('shSaved'));await loadShops();}catch(e){toast('⚠️ '+e.message);}finally{b.disabled=false;}}
async function deleteShop(){const id=$('#shId').value;if(!id||!confirm(t('shDelQ')))return;try{await apiPost('/api/shops',{action:'delete',id});closeShopForm();toast(t('shDeleted'));await loadShops();}catch(e){toast('⚠️ '+e.message);}}
async function shopSuggest(){try{await apiPost('/api/shops',{action:'suggest'});toast('✓ '+t('shSuggested'));await loadShops();setTimeout(loadShops,15000);}catch(e){toast('⚠️ '+e.message);}}

/* ---------- SHOPPING MODE ---------- */
let trip=null,wake=null;
function tripKey(){return 'sl_trip';}
function shopStart(){
  const {usItems,noOffer,main}=currentPlan();
  const saved=JSON.parse(localStorage.getItem(tripKey())||'null');
  if(saved&&Date.now()-saved.started<12*3600e3&&confirm(t('resumeTrip'))){trip=saved;}
  else{
    const groups=[];
    for(const st of main.set)groups.push({store:st,town:townOf(st),lines:main.assign[st].map(x=>({id:x.it.id,name:x.it.name,qty:x.it.qty,tag:x.it.tag,price:x.p,store:st,done:false}))});
    const us_=it=>usualStore[it.name.toLowerCase()];
    const other=[...main.missing.map(it=>{const o=Object.entries(cache.results[it.id].byStore).sort((a,b)=>pp(a[1])-pp(b[1]))[0];return {id:it.id,name:it.name,qty:it.qty,price:pp(o[1]),store:o[0],hint:o[0],done:false};}),...noOffer.filter(it=>!main.set.includes(us_(it))).map(it=>({id:it.id,name:it.name,qty:it.qty,tag:it.tag,price:Number(it.price||0),store:'',hint:us_(it)?t('usuallyAt')+' '+us_(it):'',done:false}))];
    for(const it of noOffer.filter(it=>main.set.includes(us_(it)))){const g=groups.find(g=>g.store===us_(it));if(g)g.lines.push({id:it.id,name:it.name,qty:it.qty,tag:it.tag,price:Number(it.price||0),store:us_(it),hint:t('usuallyHere'),done:false});}
    if(other.length)groups.push({store:'',town:'',lines:other});
    if(usItems.length)groups.push({store:'commissary',town:'',lines:usItems.map(it=>({id:it.id,name:it.name,qty:it.qty,price:Number(it.price||0),store:'Commissary',cur:'USD',done:false}))});
    for(const g of groups){const tbl=(meta.aisle||{})[g.store];if(tbl){g.lines.sort((a,b)=>((tbl[a.name.toLowerCase()]??1.5)-(tbl[b.name.toLowerCase()]??1.5)));g.learned=true;}}
    trip={started:Date.now(),stores:main.set,km:main.km,fuel:main.fuel,saved:main.saved,groups};
  }
  localStorage.setItem(tripKey(),JSON.stringify(trip));
  $('#shop').classList.add('on');document.body.style.overflow='hidden';renderShop();
  if(navigator.wakeLock)navigator.wakeLock.request('screen').then(w=>wake=w).catch(()=>{});
}
function renderShop(){
  const all=trip.groups.flatMap(g=>g.lines),done=all.filter(l=>l.done);
  $('#shopTitle').textContent=trip.stores.join(' + ')||t('shopping');
  $('#shopCount').textContent=`${done.length}/${all.length}`;$('#shopProg').style.width=(all.length?done.length/all.length*100:0)+'%';
  $('#shopBody').innerHTML=trip.groups.map((g,gi)=>{const sub=g.lines.reduce((a,l)=>a+(l.price||0),0);
    const title=g.store==='commissary'?t('commissary'):g.store?`${esc(g.store)} <span style="font-weight:400;text-transform:none">${esc(g.town)} ${hoursTag(g.store)}</span>`:t('otherStore');
    return `<div class="grp"><h3><span>${title}</span><span>${g.store==='commissary'?usd(sub):eur(sub)}</span></h3>${g.lines.map((l,li)=>`<div class="si ${l.done?'done':''}" onclick="shopTick(${gi},${li})"><div class="cb">${l.done?'<svg class="ic" style="width:16px;height:16px;stroke-width:3"><use href="#i-check"/></svg>':''}</div><div class="nm">${esc(l.name)}${l.qty?` <span class="mut sm">×${esc(l.qty)}</span>`:''}${l.tag?` <span class="chip w" style="font-size:.7em">${esc(l.tag)}</span>`:''}${l.hint?`<div class="xs mut">${esc(l.hint)}</div>`:''}</div><div class="pr">${l.price?(l.cur==='USD'?usd(l.price):eur(l.price)):''}</div></div>`).join('')}</div>`;}).join('');
  const eurSum=done.filter(l=>l.cur!=='USD').reduce((a,l)=>a+(l.price||0),0);
  $('#shopSum').textContent=`${t('inCart')}: ${eur(eurSum)}`;
  $('#shopDone').textContent=done.length===all.length?'✓ '+t('finishTrip'):t('finishTrip');
}
function shopTick(gi,li){const l=trip.groups[gi].lines[li];l.done=!l.done;if(l.done)l.seq=(trip.seq=(trip.seq||0)+1);if(navigator.vibrate)navigator.vibrate(10);localStorage.setItem(tripKey(),JSON.stringify(trip));renderShop();}
function shopClose(){$('#shop').classList.remove('on');document.body.style.overflow='';if(wake){wake.release().catch(()=>{});wake=null;}}
async function shopFinish(){
  const all=trip.groups.flatMap(g=>g.lines),done=all.filter(l=>l.done);
  if(!done.length){if(confirm(t('abortTrip'))){localStorage.removeItem(tripKey());shopClose();}return;}
  const clear=confirm(t('finishQ').replace('{n}',done.length));
  const b=$('#shopDone');b.disabled=true;
  try{
    const planned=done.filter(l=>l.cur!=='USD').reduce((a,l)=>a+(l.price||0),0);let paid=null;
    if(meta.ocr){const r=await rcOpen(all.filter(l=>l.cur!=='USD').map((l,k)=>({id:k,name:l.name,done:l.done})).sort((a,b)=>b.done-a.done),planned);if(!r){b.disabled=false;return;}paid=r.paid;
      if(r.upd){const eurLines=all.filter(l=>l.cur!=='USD');for(const u of r.upd){const l=eurLines[u.id];if(l){l.price=u.price;l.done=true;l.paidPrice=true;if(r.store&&!l.store)l.store=r.store;}}
        for(const x of r.extra)all.push({name:x.name,price:x.price,store:x.store||trip.stores[0]||'',done:true,extra:true});}}
    else{const pv=prompt(t('paidQ'),planned?planned.toFixed(2):'');paid=pv&&!isNaN(parseFloat(pv.replace(',','.')))?parseFloat(pv.replace(',','.')):null;}
    const aisle={};for(const g of trip.groups){if(!g.store||g.store==='commissary')continue;const seq=g.lines.filter(l=>l.done&&l.seq).sort((a,b)=>a.seq-b.seq).map(l=>l.name);if(seq.length>=2)aisle[g.store]=seq;}
    const savedNow=done.reduce((a,l)=>{const it=items.find(i=>i.id===l.id);return a+(it&&it.price&&l.store&&l.store!=='Commissary'?Math.max(0,it.price-l.price):0);},0);
    hist=await api('/api/history',{stores:trip.stores,km:trip.km,fuel:trip.fuel,saved:savedNow,paid,aisle,receipt:all.some(l=>l.paidPrice||l.extra),lines:all.map(l=>({name:l.name,price:l.price,store:l.store,bought:l.done,cur:l.cur||'EUR'}))});
    if(clear)await api('/api/items/bulk',{ids:all.filter(l=>l.done&&l.id!=null).map(l=>l.id),checked:false});
    localStorage.removeItem(tripKey());shopClose();await load();go('plan');toast('✓ '+t('tripSaved'));
  }catch(e){toast('⚠️ '+e.message);}
  b.disabled=false;
}

/* ---------- DEVICES ---------- */
async function renderDevices(){const el=$('#devices');if(!el)return;let d;try{d=await api('/api/devices');}catch(e){el.innerHTML='';el.style.display='none';return;}
  if(!d.devices.length&&!d.legacy_allowed){el.style.display='none';return;}el.style.display='';
  const fmt=ts=>esc(String(ts||''));
  let h=`<div class="st b" style="margin-bottom:4px">${t('devices')} <span class="xs mut" style="font-weight:400">${d.devices.length}</span></div>`;
  h+=d.devices.map(x=>`<div class="kv" style="align-items:flex-start"><span><b>${esc(x.name||'?')}</b>${x.current?` <span class="xs acc">· ${t('devThis')}</span>`:''}<br><span class="xs mut">${t('devSeen')} ${fmt(x.seen)}</span></span><span style="white-space:nowrap">${x.current?`<button type="button" class="btn s g" data-id="${esc(x.id)}" onclick="devRename(this.dataset.id)">${t('devRename')}</button>`:`<button type="button" class="btn s g" data-id="${esc(x.id)}" onclick="devRevoke(this.dataset.id)">${t('devRevoke')}</button>`}</span></div>`).join('');
  if(d.legacy_allowed)h+=`<div class="kv xs warn">${t('devLegacy')}</div>`;
  if(d.devices.length>1||d.legacy_allowed)h+=`<button type="button" class="btn s" style="margin-top:8px" onclick="devRevokeAll()">${t('devAll')}</button>`;
  el.innerHTML=h;}
async function devRename(id){const n=prompt(t('devNameQ'));if(!n)return;try{await api('/api/devices',{id,name:n});renderDevices();}catch(e){toast('⚠️ '+e.message);}}
async function devRevoke(id){try{await api('/api/devices',{id});renderDevices();toast('✓');}catch(e){toast('⚠️ '+e.message);}}
async function devRevokeAll(){if(!confirm(t('devAllQ')))return;try{await api('/api/devices',{all:true});renderDevices();toast('✓');}catch(e){toast('⚠️ '+e.message);}}
/* ---------- HISTORY ---------- */
let hist=[];
function renderHistory(){
  if(!hist.length)return '';
  const months={};for(const h of hist){const m=h.ts.slice(0,7);months[m]=months[m]||{goods:0,fuel:0,saved:0,n:0};months[m].goods+=(h.paid!=null?h.paid:h.goods);months[m].fuel+=h.fuel;months[m].saved+=h.saved||0;months[m].n++;}
  const keys=Object.keys(months).sort().slice(-6),mx=Math.max(...keys.map(k=>months[k].goods+months[k].fuel),1);
  const fmtM=k=>new Date(k+'-01').toLocaleDateString(lang==='de'?'de-DE':'en-US',{month:'short',year:'2-digit'});
  const cur=months[keys[keys.length-1]];
  const rows=keys.map(k=>{const m=months[k];return `<div class="mo"><span>${fmtM(k)}</span><div class="bar" title="${m.n}×"><i style="width:${Math.round((m.goods+m.fuel)/mx*100)}%"></i></div><span style="text-align:right">${eur(m.goods+m.fuel)}</span></div>`;}).join('');
  const trips=[...hist].reverse().slice(0,8).map(h=>`<div class="tr"><span>${esc(h.ts.slice(0,16))}${h.receipt?' 🧾':''}<br><span class="xs mut">${esc(h.stores.join(' + ')||t('otherStore'))} · ${h.lines.filter(l=>l.bought).length} ${t('items')}${h.km?` · ${h.km} km`:''}</span></span><span style="text-align:right;white-space:nowrap">${h.paid!=null?`${eur(h.paid)} <span class="xs mut">${t('paid')}</span>${Math.abs(h.paid-h.goods)>0.5?`<br><span class="xs ${h.paid>h.goods?'warn':'acc'}">${t('planned')} ${eur(h.goods)}</span>`:''}`:eur(h.goods)}${h.fuel?`<br><span class="xs mut">+ ${eur(h.fuel)} ${t('fuelShort')}</span>`:''}${h.usd?`<br><span class="xs" style="color:var(--us)">${usd(h.usd)}</span>`:''}</span><span class="x" data-id="${esc(h.id)}" onclick="delTrip(this.dataset.id)" title="×">×</span></div>`).join('');
  return `<div class="sec" onclick="toggleFold(this)"><h3>${t('spending')} · ${t('thisMonth')} ${eur(cur.goods+cur.fuel)}${cur.saved?` <span class="acc" style="font-weight:400">(${t('saving')} ${eur(cur.saved)})</span>`:''}</h3><svg class="ic chev"><use href="#i-chev"/></svg></div>
    <div class="fold"><div class="card hist">${rows}${meta.ocr?`<button type="button" class="btn g s" style="margin:8px 0 2px" onclick="rcFromPlan()">${t('rcPlanBtn')}</button><p class="xs mut" style="margin:0 0 8px">${t('rcPlanHint')}</p>`:''}<p class="xs mut" style="margin:8px 0 10px">${t('histNote')}</p>${trips}</div></div>`;
}
async function delTrip(id){if(!confirm(t('delTrip')))return;try{hist=await api('/api/history',{_delete:id});renderPlan();}catch(e){toast('⚠️ '+e.message);}}

/* ---------- RECIPES ---------- */
function renderRecipes(){
  const box=$('#recipes'),sel=new Set(rec.plan.selected||[]);
  $('#portions').value=rec.plan.portions||4;
  $('#moreBtn').style.display=rec.recipes.length?'':'none';
  $('#migratebar').style.display=rec.recipes.length?'':'none';
  $('#migInfo').textContent=sel.size?`${sel.size} ${t('selectedN')}`+(rec.plan.migrated?` · ✓ ${t('migrated')} ${rec.plan.migrated_ts||''}`:''):t('noSel');
  $('#migBtn').disabled=!sel.size;
  const warm=rec.warming?`<p class="xs mut" style="display:flex;align-items:center;gap:6px;margin:0 0 8px"><span class="spin"></span> ${t('warming')}</p>`:'';
  if(rec.warming&&!renderRecipes._poll){renderRecipes._poll=setTimeout(()=>{renderRecipes._poll=null;loadRecipes();},10000);}
  if(!rec.recipes.length){box.innerHTML=warm||`<p class="mut sm" style="text-align:center;padding:18px 8px">${t('recEmpty')}</p>`;return;}
  box.innerHTML=warm+rec.recipes.map(r=>{
    const on=sel.has(r.id),op=openRec.has(r.id),name=lang==='de'?r.de:r.en,steps=lang==='de'?r.de_steps:r.en_steps;
    const ings=r.ings.map(i=>{const d=i.deal,nm=esc(i.query.split(' -')[0]);return d?`<b>${nm}</b> ${amtTxt(i.amount,i.unit)} <span class="mut">${eur(i.cost)} · ${esc(d.store)}</span>`:`${nm} ${amtTxt(i.amount,i.unit)} <span class="mut">${eur(i.cost)}*</span>`;}).join(' · ');
    return `<div class="rc ${on?'sel':''} ${op?'open':''}"><div class="h" data-id="${esc(r.id)}">
      <div class="cb" data-act="rsel" data-id="${esc(r.id)}">${on?'<svg class="ic" style="width:14px;height:14px;stroke-width:3"><use href="#i-check"/></svg>':''}</div>
      <div class="ti"><div>${r.photo?`<img src="${esc(r.photo)}" alt="" style="width:34px;height:34px;object-fit:cover;border-radius:8px;vertical-align:middle;margin-right:6px">`:''}${esc(name)}${r.manual?` <span class="chip w" style="vertical-align:middle">${t('rbOwn')}</span>`:r.custom?' <span class="chip w" style="vertical-align:middle">Link</span>':''}${(r.tags||[]).map(x=>` <span class="chip" style="vertical-align:middle">${esc(x)}</span>`).join('')}</div><div class="xs mut">${eur(r.cost)} · ${eur(r.perPortion)} ${t('perPortion')} · ${Math.round(r.dealShare*100)}% ${t('onDeal')} · ${r.time} ${t('min')} · ${'★'.repeat(r.kid)}</div><div class="bar"><i style="width:${Math.round(r.dealShare*100)}%"></i></div></div>
      <svg class="ic chev mut"><use href="#i-chev"/></svg></div>
      <div class="bd"><div class="ing">${ings}</div><div class="xs mut" style="margin:4px 0">${t('pantry')}: ${esc(r.pantry)}${r.mainStores.length?' · '+r.mainStores.map(esc).join(' + '):''}</div><div>${esc(steps)}</div>${r.manual?`${r.photo?`<img src="${esc(r.photo)}" alt="" style="width:100%;max-height:220px;object-fit:cover;border-radius:12px;margin:8px 0">`:''}${r.lines&&r.lines.length?`<div class="xs mut" style="margin:6px 0">${r.portions} ${t('portions')}: ${esc(r.lines.join(' · '))}</div>`:''}${r.notes?`<div class="xs">${esc(r.notes)}</div>`:''}<div class="row2" style="justify-content:space-between;margin-top:8px"><button type="button" class="btn s g" data-id="${esc(r.id)}" onclick="event.stopPropagation();openRecipeForm(this.dataset.id)">${t('rbEditBtn')}</button><button type="button" class="btn s" style="background:transparent;color:#dc2626;border:1px solid var(--line)" data-id="${esc(r.id)}" onclick="event.stopPropagation();removeRecipe(this.dataset.id)">${t('removeRec')}</button></div>`:r.custom?`<div class="row2" style="justify-content:space-between;margin-top:8px"><a class="acc sm" href="${esc(r.url||'#')}" target="_blank" rel="noopener">${t('source')} ↗</a><button type="button" class="btn s" style="background:transparent;color:#dc2626;border:1px solid var(--line)" data-id="${esc(r.id)}" onclick="event.stopPropagation();removeRecipe(this.dataset.id)">${t('removeRec')}</button></div>`:`<div class="row2" style="justify-content:flex-end;margin-top:8px"><button type="button" class="btn s" style="background:transparent;color:var(--mut);border:1px solid var(--line)" data-id="${esc(r.id)}" onclick="event.stopPropagation();hideRecipe(this.dataset.id)">${t('hideRec')}</button></div>`}</div></div>`;}).join('')+`<p class="xs mut">${t('noOfferStar')}${rec.hidden?` · ${rec.hidden} ${t('hiddenN')} <a href="#" class="acc" onclick="unhideAll();return false">${t('unhide')}</a>`:''}</p>`;
}
document.addEventListener('click',e=>{const c=e.target.closest('[data-act="rsel"]');if(c){e.stopPropagation();const id=c.dataset.id;const s=new Set(rec.plan.selected||[]);s.has(id)?s.delete(id):s.add(id);api('/api/recipes',{selected:[...s]}).then(r=>{rec=r;renderRecipes();});}},true);
async function importRecipe(e){
  e.preventDefault();const url=$('#impUrl').value.trim();if(!url)return;const b=$('#impBtn');b.disabled=true;b.innerHTML=`<span class="spin"></span>`;$('#impResult').textContent=t('impWorking');
  try{const r=await api('/api/recipes/import',{url});
    $('#impResult').innerHTML=`✓ <b>${esc(r.name)}</b> ${t('impDone')} · ${r.n_mapped} ${t('impMapped')} · ${r.n_new} ${t('impNew')} · ${r.n_pantry} ${t('impPantry')}`;
    $('#impUrl').value='';await loadRecipes();openRec.add(r.id);renderRecipes();toast('✓ '+r.name);}
  catch(err){$('#impResult').innerHTML=`<span class="warn">⚠️ ${esc(err.message)}</span>`;}
  b.disabled=false;b.textContent=t('impBtn');
}
/* ---------- recipe builder ---------- */
let rbPhotoData='';
function openRecipeForm(id){const r=id?(rec.recipes||[]).find(x=>x.id===id):null;$('#rbId').value=r?r.id:'';$('#rbTitle').textContent=r?t('rbEdit'):t('rbNew');
  $('#rbName').value=r?(lang==='de'?r.de:r.en):'';$('#rbPortions').value=r?r.portions||4:4;$('#rbTime').value=r?r.time||30:30;$('#rbIng').value=r?(r.lines||[]).join('\n'):'';$('#rbSteps').value=r?(lang==='de'?r.de_steps:r.en_steps).replace(/^–$/,''):'';$('#rbTags').value=r?(r.tags||[]).join(', '):'';
  rbPhotoData=r?r.photo||'':'';showRecipePhoto();$('#rbResult').textContent='';$('#rsheet').classList.add('on');setTimeout(()=>$('#rbName').focus(),80);}
function closeRecipeForm(){$('#rsheet').classList.remove('on');}
function showRecipePhoto(){const im=$('#rbPreview');im.style.display=rbPhotoData?'block':'none';if(rbPhotoData)im.src=rbPhotoData;$('#rbPhotoDel').style.display=rbPhotoData?'inline-block':'none';}
function clearRecipePhoto(){rbPhotoData='';$('#rbPhoto').value='';showRecipePhoto();}
function recipePhoto(inp){const f=inp.files&&inp.files[0];if(!f)return;const img=new Image();const url=URL.createObjectURL(f);img.onload=()=>{const max=640,sc=Math.min(1,max/Math.max(img.width,img.height));const c=document.createElement('canvas');c.width=Math.round(img.width*sc);c.height=Math.round(img.height*sc);c.getContext('2d').drawImage(img,0,0,c.width,c.height);let q=0.8,d=c.toDataURL('image/jpeg',q);while(d.length>160000&&q>0.3){q-=0.1;d=c.toDataURL('image/jpeg',q);}rbPhotoData=d;showRecipePhoto();URL.revokeObjectURL(url);};img.onerror=()=>{toast('⚠️ '+t('rbPhoto'));URL.revokeObjectURL(url);};img.src=url;}
async function apiPost(u,b){return api(u,b);}
async function saveRecipeForm(e){e.preventDefault();const b=$('#rbSave');b.disabled=true;b.innerHTML='<span class="spin"></span>';
  const body={id:$('#rbId').value||undefined,title:$('#rbName').value.trim(),portions:+$('#rbPortions').value||4,time:+$('#rbTime').value||30,ingredients:$('#rbIng').value.split('\n').map(x=>x.trim()).filter(Boolean),steps:$('#rbSteps').value.trim(),tags:$('#rbTags').value,photo:rbPhotoData};
  try{const r=await apiPost('/api/recipes/custom',body);$('#rbResult').innerHTML=`✓ ${r.n_mapped} ${t('impMapped')} · ${r.n_new} ${t('impNew')} · ${r.n_pantry} ${t('impPantry')}`;await loadRecipes();openRec.add(r.id);renderRecipes();toast('✓ '+t('rbSaved'));setTimeout(closeRecipeForm,900);}
  catch(err){$('#rbResult').innerHTML=`<span class="warn">⚠️ ${esc(err.message)}</span>`;}
  b.disabled=false;b.textContent=t('save');}
async function hideRecipe(id){if(!confirm(t('hideQ')))return;try{rec=await api('/api/recipes',{hide:id});renderRecipes();toast(t('hidden'));}catch(e){toast('⚠️ '+e.message);}}
async function unhideAll(){try{rec=await api('/api/recipes',{unhide_all:true});renderRecipes();}catch(e){toast('⚠️ '+e.message);}}
async function removeRecipe(id){try{await api('/api/recipes/custom_delete',{id});await loadRecipes();}catch(e){toast('⚠️ '+e.message);}}
async function suggest(more){
  const b=$('#sugBtn');b.disabled=true;b.innerHTML=`<span class="spin"></span> ${t('firstRun')}`;
  try{rec=await api('/api/recipes',{suggest:true,more,n:5,portions:Number($('#portions').value)||4});}catch(e){toast('⚠️ '+e.message);}
  b.disabled=false;b.innerHTML=`<span>${t('suggest')}</span>`;renderRecipes();
}
async function migrate(){
  const b=$('#migBtn');b.disabled=true;
  try{const r=await api('/api/recipes/migrate',{});toast(`${t('added')}: ${r.added.length} · ${t('updatedN')}: ${r.updated.length}`);await load();await loadRecipes();go('list');
    if(r.leftovers&&r.leftovers.length){setTimeout(()=>{if(confirm(t('leftoverQ')+'\n\n'+r.leftovers.map(l=>`• ${l.name} (${t('boughtAgo')} ${l.days} ${t('days')})`).join('\n')+'\n\n'+t('leftoverAct'))){const ids=items.filter(i=>r.leftovers.some(l=>l.name.toLowerCase()===i.name.toLowerCase())).map(i=>i.id);api('/api/items/bulk',{ids,checked:false}).then(load);}},400);}}
  catch(e){toast('⚠️ '+e.message);b.disabled=false;}
}

/* ---------- SETTINGS ---------- */
function renderSettings(){
  const f=F();renderInstall();renderHealth();renderDevices();renderDupes();
  if(meta.zips)$('#zips').value=meta.zips.split(',')[0];
  $('#fCons').value=f.consumption;$('#fPrice').value=f.price_manual??'';$('#fType').value=f.fuel_type||'diesel';$('#fPriceLbl').textContent=fuelName();$('#fRefresh').textContent=t('refreshFuel').replace('{f}',fuelName());
  $('#fLive').textContent=cache.diesel?`${t('liveDiesel')}: ${Number(cache.diesel.price).toLocaleString('de-DE',{minimumFractionDigits:3})} €/l · ${cache.diesel.updated} · ${cache.diesel.source}`:'';
  const used=[...new Set(Object.values(cache.results||{}).flatMap(r=>Object.keys(r.byStore||{})))].sort(),towns=Object.keys(f.towns);
  renderRadius();
  renderSources();
  renderStores();loadShops();
  if($('#extraZips')){$('#extraZips').value=(meta.extraZips||[]).join(', ');$('#extraZipsInfo').textContent=(meta.extraZips||[]).length?'':t('extraZipsNone');}
  const ab=$('#aboutLine');if(ab)ab.innerHTML=`v${esc(meta.version||'')} · MIT License${meta.donate?` · <a class="acc" href="${esc(meta.donate)}" target="_blank" rel="noopener noreferrer">${t('donate')}</a>`:''}`;
  const setup=$('#setupBox');if(setup){setup.style.display=meta.setup_needed?'':'none';}
  $('#homeInfo').innerHTML=`${t('homeIs')}: <b>${esc(meta.home_zips||'–')}</b>${(meta.base_zips||meta.zips)!==meta.home_zips&&meta.zips?` · <a href="#" class="acc" onclick="setHome();return false">${t('setHome')}</a>`:''}`;
  $('#travelInfo').innerHTML=f.travel?`<span class="chip w">${t('travelMode')}</span> ${esc(f.home||'')}${f.profile_ts?` · <span class="xs mut">${t('travelInfo')} (${f.profile_ts})</span>`:''} <button class="btn s g" onclick="rebuildTravel()">${t('rebuild')}</button>`:'';
  $('#fStores').innerHTML=`<div class="fst xs mut"><span>${t('store')}</span><span>${t('town')}</span></div>`+
    used.map(st=>`<div class="fst"><span>${esc(st)} <span class="xs mut">${kmOf(st)} km</span></span><select data-act="storeTown" data-store="${esc(st)}">${towns.map(tw=>`<option ${townOf(st)===tw?'selected':''}>${esc(tw)}</option>`).join('')}</select></div>`).join('')+
    `<div class="fst xs mut" style="margin-top:8px"><span>${t('town')}</span><span>${t('km')}</span></div>`+
    towns.map(tw=>`<div class="fst"><span>${esc(tw)}</span><input type="number" step="0.1" min="0" value="${Number(f.towns[tw])||0}" data-act="townKm" data-town="${esc(tw)}"></div>`).join('');
  $('#sUpd').textContent=cache.updated||'–';$('#sNext').textContent=meta.next_auto||'–';
}
async function saveFuel(obj){const r=await api('/api/settings',{fuel:obj});meta.fuel=r.fuel;renderPlan();renderSettings();}
async function refreshDiesel(){try{cache.diesel=await api('/api/diesel',{});renderPlan();renderSettings();toast('⛽ '+Number(cache.diesel.price).toLocaleString('de-DE',{minimumFractionDigits:3})+' €/l');}catch(e){toast('⚠️ '+e.message);}}
async function saveZips(){const v=$('#zips').value.trim().replace(/\s*,\s*/g,',');if(!/^\d{5}(,\d{5}){0,7}$/.test(v)){toast(t('zipBad'));return;}if(v!==(meta.default_zips||'').split(',')[0])toast(t('building'));try{await api('/api/settings',{zips:v});}catch(e){toast('⚠️ '+e.message);return;}meta=await api('/api/meta');renderAll();runSearch();}
async function rebuildTravel(){toast(t('building'));try{await api('/api/settings',{rebuild_travel:true});meta=await api('/api/meta');renderAll();toast('✓');}catch(e){toast('⚠️ '+e.message);}}
async function resetZips(){if(!meta.home_zips){toast(t('zipBad'));return;}await api('/api/settings',{zips:meta.home_zips});meta=await api('/api/meta');renderAll();runSearch();}
document.addEventListener('change',e=>{
  const el=e.target,act=el.dataset.act;
  if(el.id==='fPrice')return saveFuel({price_manual:el.value===''?null:Number(el.value)});
  if(el.id==='fCons')return saveFuel({consumption:Number(el.value)||6});
  if(el.id==='fType'){cache.diesel=null;return saveFuel({fuel_type:el.value}).then(refreshDiesel);}
  if(act==='storeTown')return saveFuel({stores:{[el.dataset.store]:el.value}});
  if(act==='townKm')return saveFuel({towns:{[el.dataset.town]:Number(el.value)||0}});
  if(el.id==='portions')api('/api/recipes',{portions:Number(el.value)||4}).then(r=>{rec=r;renderRecipes();});
});
async function runSearch(){
  const b=$('#refBtn');b.disabled=true;b.innerHTML='<span class="spin"></span>';toast(t('refreshing'));
  try{cache=inflate(await api('/api/search',{}));meta=await api('/api/meta');toast('✓ '+t('refreshed'));}catch(e){toast('⚠️ '+e.message);}
  b.disabled=false;b.innerHTML='<svg class="ic"><use href="#i-ref"/></svg>';renderAll();
}

/* ---------- RE-ADD / VOICE / SHARE / BACKUP / PROFILE PIN ---------- */
async function readdOne(id,name){try{if(id!=null)items=await api('/api/items/'+id,{checked:true});else items=await api('/api/items',{name,cat:'local',checked:true});readd=readd.filter(r=>r.name!==name);renderList();renderPlan();toast('+ '+name);}catch(e){toast('⚠️ '+e.message);}}
const speechOK=()=>!!(window.SpeechRecognition||window.webkitSpeechRecognition);
let recog=null;
function voiceAdd(){
  if(recog){recog.stop();return;}
  const R=window.SpeechRecognition||window.webkitSpeechRecognition;recog=new R();recog.lang=lang==='de'?'de-DE':'en-US';recog.interimResults=true;recog.continuous=false;
  const b=$('#micBtn'),hint=$('#micHint');b.style.background='#dc2626';b.style.color='#fff';hint.textContent=t('listening');
  recog.onresult=e=>{const txt=[...e.results].map(r=>r[0].transcript).join(' ');hint.textContent='„'+txt+'“';if(e.results[e.results.length-1].isFinal)voiceCommit(txt);};
  recog.onerror=e=>{hint.textContent=t('voiceErr')+' '+e.error;};
  recog.onend=()=>{recog=null;b.style.background='';b.style.color='';};
  recog.start();
}
async function voiceCommit(txt){
  const parts=txt.split(/\s*(?:,|;| und | and |\.)\s*/i).map(s=>s.trim()).filter(s=>s.length>1);
  if(!parts.length)return;let n=0;
  for(const raw of parts){
    const m=raw.match(/^(\d+)\s*(?:x|mal)?\s+(.+)$/i);const qty=m?m[1]:'',name=(m?m[2]:raw).replace(/^(noch|bitte|einmal|once|some|more)\s+/i,'');
    const cap=name.charAt(0).toUpperCase()+name.slice(1);
    const hit=items.find(i=>i.name.toLowerCase()===cap.toLowerCase());
    try{if(hit)items=await api('/api/items/'+hit.id,{checked:true,...(qty?{qty}:{})});else items=await api('/api/items',{name:cap,cat:'local',qty,checked:true});n++;}catch(e){}
  }
  closeDrawer();renderList();renderPlan();toast(`🎙 ${n} ${t('items')}`);
  const nid=items.filter(i=>!cache.results[i.id]).map(i=>i.id);if(nid.length){try{cache=inflate(await api('/api/search',{ids:nid}));}catch(e){}renderList();renderPlan();}
}
function shareList(){
  const sel=items.filter(i=>i.checked);const txt=`${t('title')} ${new Date().toLocaleDateString(lang==='de'?'de-DE':'en-US')}\n`+sel.map(i=>{const b=i.cat==='commissary'?null:best(i.id);return `☐ ${i.name}${i.qty?' ×'+i.qty:''}${b?` – ${eur(pp(b))} @ ${b.store}`:''}`;}).join('\n');
  if(navigator.vibrate)navigator.vibrate(10);
  if(navigator.share){navigator.share({title:t('title'),text:txt}).catch(()=>{});return;}
  if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(txt).then(()=>toast('✓ '+t('copied')),()=>window.open('https://wa.me/?text='+encodeURIComponent(txt),'_blank'));}else window.open('https://wa.me/?text='+encodeURIComponent(txt),'_blank');
}
function downloadBackup(){fetch('/api/backup',{headers:{'X-Requested-With':'shopping-list','X-Session':localStorage.getItem('sl_session')||''}}).then(r=>r.blob()).then(b=>{const a=document.createElement('a');a.href=URL.createObjectURL(b);a.download='einkaufsliste-backup.zip';a.click();});}
function allTokens(){const o=[];for(let i=0;i<localStorage.length;i++){const k=localStorage.key(i);if(k.startsWith('sl_ptoken_')&&localStorage.getItem(k))o.push(k.slice(10)+':'+localStorage.getItem(k));}return o.join(',');}
async function unlockProfile(pid){
  const p=profiles.find(x=>x.id===pid);const pin=prompt(t('profPinQ').replace('{n}',p?p.name:pid));if(pin==null)return false;
  try{const r=await api('/api/profiles',{unlock:pid,pin});localStorage.setItem('sl_ptoken_'+pid,r.token||'');return true;}catch(e){toast('⚠️ '+e.message);return false;}
}
async function joinFamily(fid){   // family PIN only – names of other families are never shown
  const pin=prompt(t('famPinQ'));if(pin==null)return false;
  try{const r=await api('/api/profiles',fid?{unlock:fid,pin}:{join:1,pin});localStorage.setItem('sl_ptoken_'+(fid||r.family),r.token||'');return true;}catch(e){toast('⚠️ '+e.message);return false;}
}
async function joinFamilyBtn(){if(!await joinFamily(''))return;try{profiles=await api('/api/profiles');renderProfiles();toast('✓ '+t('famJoined'));}catch(e){toast('⚠️ '+e.message);}}
async function setProfilePin(){
  const pid=localStorage.getItem('sl_profile');const me=profiles.find(x=>x.id===pid);const pin=prompt(t(me&&me.primary?'famPinSet':'profPinSet'));if(pin==null)return;
  try{const r=await api('/api/profiles',{setpin:pid,pin:pin.trim()});profiles=r.profiles;localStorage.setItem('sl_ptoken_'+pid,r.token||'');toast(pin.trim()?t('profPinOn'):t('profPinOff'));}catch(e){toast('⚠️ '+e.message);}
}

/* ---------- PROFILES (families: primary + members) ---------- */
function openProfiles(){renderProfiles();$('#profSheet').classList.add('on');}
function closeProfiles(){$('#profSheet').classList.remove('on');}
function pickEmoji(b){b.parentNode.querySelectorAll('button').forEach(x=>x.classList.remove('on'));b.classList.add('on');}
function profRow(p,cur){return `<div class="prow ${p.id===cur?'on':''} ${p.primary?'':'sub'}" data-id="${esc(p.id)}" onclick="switchProfile(this.dataset.id)" role="button"><div class="av">${esc(p.emoji||'🛒')}</div><div class="nm"><b>${esc(p.name)}${p.id===cur?`<span class="tag">${t('active')}</span>`:''}${p.primary?`<span class="tag fam">${t('famTag')}</span>`:''}${p.locked?'<span title="PIN">🔒</span>':''}</b><span>PLZ ${esc(p.zips)} · ${p.n} ${t('onList')}</span></div>
    <div class="acts">${p.manage?`<button type="button" data-id="${esc(p.id)}" onclick="event.stopPropagation();renameProfile(this.dataset.id)" aria-label="rename" title="${t('rename')}">✎</button>`:''}${p.manage&&profiles.length>1?`<button type="button" class="del" data-id="${esc(p.id)}" onclick="event.stopPropagation();deleteProfile(this.dataset.id)" aria-label="delete" title="${t('delete')}"><svg class="ic"><use href="#i-trash"/></svg></button>`:''}</div></div>`;}
function renderProfiles(){
  const cur=localStorage.getItem('sl_profile');const fams=[];
  profiles.forEach(p=>{let f=fams.find(x=>x.id===p.family);if(!f){f={id:p.family,rows:[]};fams.push(f);}f.rows.push(p);});
  $('#profList').innerHTML=fams.map(f=>{const prim=f.rows.find(p=>p.primary);const members=f.rows.filter(p=>!p.primary);
    return `<div class="fam">${prim?profRow(prim,cur):''}${members.map(p=>profRow(p,cur)).join('')}${prim&&prim.id===cur&&prim.manage?`<button type="button" class="addmem" data-id="${esc(prim.id)}" onclick="addMember(this.dataset.id)">+ ${t('famAdd')}</button>`:''}</div>`;}).join('')
    +`<button type="button" class="addmem join" onclick="joinFamilyBtn()">🔑 ${t('famJoin')}</button>`;
}
async function addMember(fid){const name=prompt(t('famMemberQ'));if(!name||!name.trim())return;
  try{const r=await api('/api/profiles',{create:name.trim(),family:fid,emoji:'🙂'});profiles=r.profiles;renderProfiles();toast('✓ '+name.trim());}catch(e){toast('⚠️ '+e.message);}}
async function switchProfile(id){localStorage.setItem('sl_profile',id);localStorage.removeItem('sl_trip');closeProfiles();$('#list').innerHTML='';try{await load();await loadRecipes();toast('✓ '+(profiles.find(p=>p.id===id)||{}).name);}catch(e){toast('⚠️ '+e.message);}}
async function createProfile(e){e.preventDefault();const name=$('#pName').value.trim(),zips=$('#pZip').value.trim(),emoji=($('#pEmoji .on')||{}).textContent||'🛒';
  if(zips&&!/^\d{5}$/.test(zips)){toast(t('zipBad'));return;}
  try{const r=await api('/api/profiles',{create:name,zips,emoji});profiles=r.profiles;$('#pName').value='';$('#pZip').value='';await switchProfile(r.id);toast(t('building'));}catch(err){toast('⚠️ '+err.message);}}
async function renameProfile(id){const p=profiles.find(x=>x.id===id);const name=prompt(t('profName'),p.name);if(!name)return;try{profiles=(await api('/api/profiles',{rename:id,name})).profiles;renderProfiles();renderAll();}catch(e){toast('⚠️ '+e.message);}}
async function deleteProfile(id){const p=profiles.find(x=>x.id===id);if(!confirm(t(p.primary?'famDelQ':'profDelQ').replace('{n}',p.name)))return;try{profiles=(await api('/api/profiles',{delete:id})).profiles;if(!profiles.some(x=>x.id===localStorage.getItem('sl_profile')))await switchProfile(profiles[0].id);else renderProfiles();}catch(e){toast('⚠️ '+e.message);}}

/* ---------- BARCODE SCANNER ---------- */
let scanStream=null,scanTimer=null,scanReader=null,scanLast='';
async function scanOpen(){
  $('#scan').classList.add('on');$('#scanRes').innerHTML=`<span class="mut">${t('scanHint')}</span>`;scanLast='';
  const v=$('#scanVideo');
  try{scanStream=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:'environment'},width:{ideal:1280},height:{ideal:720}}});v.srcObject=scanStream;await v.play();}
  catch(e){$('#scanRes').innerHTML=`<span class="warn">${t('noCam')}</span>`;return;}
  if('BarcodeDetector' in window){
    const det=new BarcodeDetector({formats:['ean_13','ean_8','upc_a','upc_e','code_128']});
    scanTimer=setInterval(async()=>{if(v.readyState<2)return;try{const codes=await det.detect(v);if(codes.length)scanFound(codes[0].rawValue);}catch(e){}},300);
  }else{
    try{if(!window.ZXing)await new Promise((ok,bad)=>{const s=document.createElement('script');s.src='/static/zxing.min.js';s.onload=ok;s.onerror=bad;document.head.appendChild(s);});
      scanReader=new ZXing.BrowserMultiFormatReader();scanReader.decodeFromVideoElement(v,(res)=>{if(res)scanFound(res.getText());});}
    catch(e){$('#scanRes').innerHTML=`<span class="warn">${t('noScanner')}</span>`;}
  }
}
function scanClose(){$('#scan').classList.remove('on');clearInterval(scanTimer);scanTimer=null;if(scanReader){try{scanReader.reset();}catch(e){}scanReader=null;}if(scanStream){scanStream.getTracks().forEach(t=>t.stop());scanStream=null;}}
async function scanFound(code){
  code=String(code).replace(/\D/g,'');if(!code||code===scanLast)return;scanLast=code;if(navigator.vibrate)navigator.vibrate(40);
  $('#scanRes').innerHTML=`<span class="spin"></span> ${code} …`;
  try{const r=await api('/api/barcode?code='+code);
    if(!r.found){$('#scanRes').innerHTML=`<b>${code}</b> – ${t('scanUnknown')} <button class="btn s" data-c="${esc(code)}" onclick="scanUse('','',this.dataset.c)">${t('scanUseCode')}</button>`;return;}
    $('#scanRes').innerHTML=`<b>${esc(r.name)}</b>${r.brand?` <span class="mut">· ${esc(r.brand)}</span>`:''}${r.size?` <span class="mut">· ${esc(r.size)}</span>`:''}<br><button class="btn s" style="margin-top:8px" data-q="${esc(r.query)}" data-s="${esc(r.size)}" data-c="${esc(code)}" onclick="scanUse(this.dataset.q,this.dataset.s,this.dataset.c)">${t('scanUse')}</button> <button class="btn s g" style="margin-top:8px" onclick="scanLast=''">${t('scanAgain')}</button>`;
  }catch(e){$('#scanRes').innerHTML=`<span class="warn">⚠️ ${esc(e.message)}</span>`;}
}
function scanUse(name,size,code){scanClose();if(!$('#aN'))openAdd();setTimeout(()=>{$('#aN').value=name||('EAN '+code);if(size)$('#aS').value=size;$('#aN').focus();},100);}
function scanManual(e){e.preventDefault();const c=$('#scanCode').value.trim();if(c){scanLast='';scanFound(c);}}

/* ---------- HEALTH / DUPES ---------- */
function renderHealth(){const el=$('#health');if(!el)return;const names={offers:t('hOffers'),diesel:t('hDiesel'),barcode:t('hBarcode'),geocode:t('hGeo'),recipe_import:t('hImport'),backup:t('hBackup')};
  el.innerHTML=Object.entries(names).map(([k,n])=>{const s=health[k];if(!s)return `<div class="kv"><span>${n}</span><span class="mut">–</span></div>`;
    return `<div class="kv"><span>${n}</span><span class="${s.ok?'acc':'warn'}" title="${esc(s.err||'')}">${s.ok?'✓':'✗'} ${esc(s.ts||'')}${s.ok?'':' · '+esc((s.err||'').slice(0,40))}</span></div>`;}).join('');}
function renderDupes(){const el=$('#dupes');if(!el)return;if(!dupes.length){el.innerHTML='';return;}
  el.innerHTML=`<div class="kv" style="display:block"><b>${t('dupesTitle')}</b>${dupes.map(g=>`<div class="row2" style="margin-top:6px;justify-content:space-between"><span>${g.map(x=>esc(x.name)).join(' ≈ ')}</span><button class="btn s g" onclick="mergeItems(${g[0].id},[${g.slice(1).map(x=>x.id).join(',')}])">${t('merge')}</button></div>`).join('')}</div>`;}
async function mergeItems(keep,drop){try{await api('/api/items/merge',{keep,drop});await load();toast('✓');}catch(e){toast('⚠️ '+e.message);}}

/* ---------- UI size ---------- */
function setSize(sz){localStorage.setItem('sl_size',sz);document.documentElement.dataset.size=sz;document.querySelectorAll('#sizeSeg button').forEach(b=>b.classList.toggle('on',b.dataset.size===sz));}
setSize(localStorage.getItem('sl_size')||'m');
/* ---------- PWA ---------- */
let installEvt=null;
const standalone=()=>window.matchMedia('(display-mode: standalone)').matches||navigator.standalone===true;
function renderInstall(){
  const card=$('#installCard'),ua=navigator.userAgent,ios=/iphone|ipad|ipod/i.test(ua)||(navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1),android=/android/i.test(ua),framed=window.top!==window.self;
  card.style.display='';
  if(standalone()){$('#installHint').textContent=t('installed');$('#installBtn').style.display='none';return;}
  if(framed){$('#installHint').innerHTML=t('installFramed')+` <a class="acc" href="${location.origin}" target="_blank" rel="noopener">${location.host} ↗</a>`;$('#installBtn').style.display='none';return;}
  if(installEvt){$('#installHint').textContent=t('installAndroid');$('#installBtn').style.display='';return;}
  $('#installHint').textContent=ios?t('installIos'):android?t('installAndroidManual'):t('installDesktop');$('#installBtn').style.display='none';
}
window.addEventListener('beforeinstallprompt',e=>{e.preventDefault();installEvt=e;renderInstall();});
window.addEventListener('appinstalled',()=>{installEvt=null;renderInstall();});
async function installApp(){if(!installEvt)return;installEvt.prompt();await installEvt.userChoice;installEvt=null;renderInstall();}
/* stale-tab guard: an app left open for days reloads itself when the server has a newer build (checked on return to foreground, max every 30 min) */
let _verChk=Date.now();
document.addEventListener('visibilitychange',async()=>{if(document.visibilityState!=='visible'||Date.now()-_verChk<30*60e3||($('#shop')&&$('#shop').classList.contains('on')))return;_verChk=Date.now();
  try{const html=await (await fetch('/',{cache:'no-store',headers:{'X-Session':localStorage.getItem('sl_session')||''}})).text();const m=html.match(/app\.js\?v=([a-f0-9]+)/);const cur=(document.querySelector('script[src*="app.js?v="]')||{}).src||'';
    if(m&&cur&&!cur.includes(m[1])){toast('⬆️ Update …');setTimeout(()=>location.reload(),800);}}catch(e){}});
if('serviceWorker' in navigator&&(location.protocol==='https:'||location.hostname==='localhost'))navigator.serviceWorker.register('/static/sw.js',{scope:'/'}).catch(()=>{});
window.addEventListener('offline',()=>toast(t('offline')));
/* ---------- boot ---------- */
applyLang();
go(localStorage.getItem('tab')||'list');
(async()=>{if(!await finishPendingLogout()){pendingLogoutScreen();return;}
load().then(()=>{if(!localStorage.getItem('tab')&&items.some(i=>i.checked))go('plan');}).catch(e=>{console.error(e);
  const box=document.createElement('div');box.className='card';box.style.cssText='border-color:#f59e0b;background:#fef3c7;color:#111';
  box.innerHTML=`<b>⚠️ ${lang==='de'?'Server gerade nicht erreichbar':'Can’t reach the server right now'}</b><br><span class="sm">${lang==='de'?'Neuer Versuch in 10 s … (Netbook/Tailscale prüfen, falls es nicht wiederkommt)':'Retrying in 10 s … (check the netbook / Tailscale if it does not come back)'} <span class="mut">(${esc(e.message)})</span></span>`;
  setTimeout(()=>load().then(()=>{box.remove();renderAll();}).catch(()=>location.reload()),10000);
  document.querySelector('main').prepend(box);});
loadRecipes();})();

/* ---------- RECEIPT SCAN (v42) ---------- */
let rc=null;   // {cands:[{id,name,price,done}], items:[], store, date, total, resolve}
function rcOpen(cands,plannedTotal){
  return new Promise(resolve=>{
    rc={cands,items:[],store:'',date:'',total:null,planned:plannedTotal||0,resolve};
    rcRender('choose');$('#rcsheet').classList.add('on');
  });
}
function rcClose(result){$('#rcsheet').classList.remove('on');const r=rc;rc=null;if(r)r.resolve(result||null);}
function rcRender(state){
  const b=$('#rcBody');
  if(state==='choose'){
    b.innerHTML=`<p class="xs mut" style="margin:0 0 10px">${t('rcHint')}</p>
      <label class="btn" style="display:block;text-align:center;margin-bottom:8px;cursor:pointer">${t('rcScan')}<input type="file" accept="image/*" capture="environment" style="display:none" onchange="rcPhoto(this)"></label>
      <p class="xs mut" style="margin:0 0 10px">${t('rcHintQuality')}</p>
      <div style="display:flex;gap:8px;flex-wrap:wrap"><button type="button" class="btn g s" style="flex:1;min-width:140px" onclick="rcTotalOnly()">${t('rcTotal')}</button><button type="button" class="btn g s" style="flex:1;min-width:140px" onclick="rcClose({paid:null})">${t('rcSkip')}</button></div>`;
  }else if(state==='reading'){
    b.innerHTML=`<p style="margin:10px 0;text-align:center">⏳ ${t('rcReading')}</p><div class="prog"><i id="rcProg" style="width:5%"></i></div>`;
  }else if(state==='review'){rcReview();}
}
function rcTotalOnly(){const pv=prompt(t('paidQ'),rc.planned?rc.planned.toFixed(2):'');const paid=pv&&!isNaN(parseFloat(pv.replace(',','.')))?parseFloat(pv.replace(',','.')):null;rcClose({paid});}
function rcPhoto(inp){const f=inp.files&&inp.files[0];if(!f||!rc)return;const my=rc;const img=new Image();const url=URL.createObjectURL(f);   // my: this dialog – a closed scan must never update a later one
  img.onload=async()=>{URL.revokeObjectURL(url);const max=2200;let src=img,w=img.width,h=img.height;
    while(Math.max(w,h)>2*max){const h2=document.createElement('canvas');h2.width=Math.round(w/2);h2.height=Math.round(h/2);const g=h2.getContext('2d');g.imageSmoothingQuality='high';g.drawImage(src,0,0,h2.width,h2.height);src=h2;w=h2.width;h=h2.height;}   // halve step by step – a single big downscale aliases the small print
    const sc=Math.min(1,max/Math.max(w,h));const c=document.createElement('canvas');c.width=Math.round(w*sc);c.height=Math.round(h*sc);const x=c.getContext('2d');x.imageSmoothingQuality='high';x.filter='grayscale(1)';x.drawImage(src,0,0,c.width,c.height);
    let q=0.8,data=c.toDataURL('image/jpeg',q);while(data.length>1150000&&q>0.4){q-=0.1;data=c.toDataURL('image/jpeg',q);}
    if(rc!==my)return;rcRender('reading');
    try{
      const {id}=await api('/api/receipt',{photo:data,candidates:my.cands.map(c=>({id:c.id,name:c.name}))});
      const t0=Date.now();let st;   // server budget: 420 s per job (receipt.py JOB_BUDGET) – poll up to 600 s
      while(true){await new Promise(r=>setTimeout(r,2500));if(rc!==my)return;st=await api('/api/receipt/status',{id});if(st.state!=='pending')break;const p=$('#rcProg');if(p)p.style.width=Math.min(95,5+(Date.now()-t0)/2400)+'%';if(Date.now()-t0>600e3)throw new Error(t('rcTimeout'));}
      if(rc!==my)return;
      if(st.state!=='done')throw new Error((st.result&&st.result.error)||t('rcErr'));
      const r=st.result;
      if(!r.items.length){toast('⚠️ '+t('rcNone'));rcRender('choose');return;}
      for(const it of r.items){it.sel=it.match!=null?String(it.match):'new';if(it.flag==='deposit')it.sel='ignore';}
      my.items.push(...r.items);my.store=my.store||r.store;my.date=my.date||r.date;if(r.total!=null)my.total=r.total;
      toast(t('rcMatched').replace('{n}',r.items.filter(i=>i.match!=null).length).replace('{m}',r.items.length));
      rcRender('review');
    }catch(e){if(rc!==my)return;toast('⚠️ '+(/tesseract/.test(e.message)?t('rcNoOcr'):e.message));rcRender(rc.items.length?'review':'choose');}
  };img.src=url;}
function rcReview(){
  const b=$('#rcBody');const used=new Set(rc.items.map(i=>i.sel));
  const opts=i=>`<option value="new"${i.sel==='new'?' selected':''}>${t('rcNew')}</option><option value="ignore"${i.sel==='ignore'?' selected':''}>${t('rcIgnore')}</option>`+rc.cands.map(c=>`<option value="${c.id}"${String(c.id)===i.sel?' selected':''}${used.has(String(c.id))&&String(c.id)!==i.sel?' disabled':''}>${esc(c.name)}${c.done===false?' ○':''}</option>`).join('');
  const rows=rc.items.map((i,k)=>`<div class="rcrow${i.sel==='ignore'?' off':''}"><div class="rcl"><b>${esc(i.name)}</b>${i.qty&&i.qty!==1?` <span class="xs mut">×${i.qty}${i.unit?` à ${eur(i.unit)}`:''}</span>`:''}${i.discount?` <span class="xs acc">${eur(i.discount)}</span>`:''}${i.flag==='check'?`<div class="xs warn">⚠ ${t('rcCheck')}</div>`:i.flag==='unreadable'||i.price==null?`<div class="xs warn">⚠ ${t('rcUnread')}</div>`:i.flag==='deposit'?`<div class="xs mut">${t('rcDeposit')}</div>`:''}
      <select data-k="${k}" onchange="rcSel(this)">${opts(i)}</select></div>
      <input class="rcp" inputmode="decimal" data-k="${k}" value="${i.price==null?'':i.price.toFixed(2).replace('.',',')}" placeholder="0,00" onchange="rcPrice(this)"></div>`).join('');
  const sum=rcSum();const tot=rc.total;const ok=tot!=null&&Math.abs(sum-tot)<0.015;
  b.innerHTML=`<div class="row2" style="gap:8px;margin-bottom:8px"><label class="xs mut" style="flex:2">${t('rcStore')}<input id="rcStore" maxlength="60" value="${esc(rc.store)}" style="width:100%" oninput="rc.store=this.value"></label><label class="xs mut" style="flex:1">${t('rcDate')}<input id="rcDate" value="${esc(rc.date)}" placeholder="JJJJ-MM-TT" style="width:100%" oninput="rc.date=this.value"></label></div>
    <label class="xs mut">${t('rcSum')}<input id="rcTotal" inputmode="decimal" value="${tot!=null?tot.toFixed(2).replace('.',','):''}" placeholder="0,00" style="width:120px;margin-left:8px" onchange="rc.total=rcNum(this.value);rcRender('review')"></label>
    <div class="xs ${ok?'acc':'warn'}" style="margin:4px 0 10px">${t('rcLinesSum')} ${eur(sum)} · ${ok?t('rcOk'):t('rcDiff')}</div>
    <div class="xs mut" style="margin-bottom:4px">${t('rcLines')}</div>${rows}
    <div style="display:flex;gap:8px;margin-top:12px"><label class="btn g" style="cursor:pointer">${t('rcMore')}<input type="file" accept="image/*" capture="environment" style="display:none" onchange="rcPhoto(this)"></label><button type="button" class="btn" style="flex:1" onclick="rcApply()">${t('rcApply')}</button><button type="button" class="btn g" onclick="rcClose(null)">${t('cancel')}</button></div>`;
}
function rcNum(v){const n=parseFloat(String(v).replace(',','.'));return isNaN(n)?null:Math.round(n*100)/100;}
function rcSum(){return Math.round(rc.items.filter(i=>i.sel!=='ignore'&&i.price!=null).reduce((a,i)=>a+i.price,0)*100)/100;}
function rcSel(s){rc.items[+s.dataset.k].sel=s.value;rcRender('review');}
function rcPrice(inp){rc.items[+inp.dataset.k].price=rcNum(inp.value);if(rc.items[+inp.dataset.k].price!=null)rc.items[+inp.dataset.k].flag='';rcRender('review');}
async function rcApply(){
  const store=(rc.store||'').trim().slice(0,60),date=(rc.date||'').trim();const total=rcNum($('#rcTotal').value);
  const upd=[],extra=[],learnMap={};
  for(const i of rc.items){if(i.sel==='ignore'||i.price==null)continue;
    if(i.sel==='new')extra.push({name:i.name.slice(0,80),price:i.price,store,bought:true,cur:'EUR'});
    else{const c=rc.cands.find(c=>String(c.id)===i.sel);if(!c)continue;const prev=upd.find(u=>u.id===c.id);if(prev)prev.price=Math.round((prev.price+i.price)*100)/100;else upd.push({id:c.id,price:i.price,store});learnMap[i.name]=c.name;}}
  if(Object.keys(learnMap).length)api('/api/receipt/learn',{map:learnMap}).catch(()=>{});
  rcClose({paid:total!=null?total:rcSum(),upd,extra,store,date});
}
/* Plan tab: log a receipt without shopping mode */
async function rcFromPlan(){
  const cands=items.filter(i=>i.cat!=='commissary').map(i=>({id:i.id,name:i.name,done:!!i.checked})).sort((a,b)=>(b.done-a.done));
  const r=await rcOpen(cands,0);if(!r||(!r.upd&&!r.extra))return;
  const lines=[...r.upd.map(u=>{const c=cands.find(c=>c.id===u.id);return {name:c.name,price:u.price,store:r.store,bought:true,cur:'EUR'};}),...r.extra];
  if(!lines.length)return;
  try{hist=await api('/api/history',{stores:r.store?[r.store]:[],km:0,fuel:0,saved:0,paid:r.paid,receipt:true,lines});
    const ids=r.upd.map(u=>u.id).filter(id=>{const it=items.find(i=>i.id===id);return it&&it.checked;});
    if(ids.length&&confirm(t('finishQ').replace('{n}',ids.length)))await api('/api/items/bulk',{ids,checked:false});
    await load();go('plan');toast('✓ '+t('rcTripSaved'));}catch(e){toast('⚠️ '+e.message);}
}
