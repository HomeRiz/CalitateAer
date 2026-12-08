# Calitate Aer - calitatea aerului RNMCA în Home Assistant

<img width="100" alt="Iconița integrării Calitate Aer" src="https://raw.githubusercontent.com/HomeRiz/CalitateAer/main/custom_components/calitateaer/brand/icon.png" />

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**[English version](README.en.md)**

Integrare Home Assistant care arată calitatea aerului pentru locurile tale, pe baza datelor Rețelei Naționale de Monitorizare a Calității Aerului (RNMCA), prin API-ul public [calitateaer.ro](https://www.calitateaer.ro).

> **Nu este afiliat RNMCA:** este un proiect independent al comunității, nerealizat, neaprobat și nesusținut de RNMCA, Ministerul Mediului, Apelor și Pădurilor sau ANPM.
>
> **Atenție:** datele sunt informative și neoficiale. Nu folosiți integrarea ca sistem de alertă. Pentru decizii care privesc sănătatea sau siguranța urmați sursele oficiale.

---

## Cuprins

- [Ce face](#ce-face)
- [Cerințe](#cerințe)
- [Obținerea datelor de acces la API](#obținerea-datelor-de-acces-la-api)
- [Instalare](#instalare)
- [Configurare](#configurare)
- [Locații](#locații)
- [Carduri](#carduri)
- [Senzori](#senzori)
- [Automatizări](#automatizări)
- [Cum se calculează scorul](#cum-se-calculează-scorul)
- [Actualizarea datelor](#actualizarea-datelor)
- [Note legale și despre date](#note-legale-și-despre-date)
- [Contribuții](#contribuții)

---

## Ce face

- Notă oficială RNMCA de la 1 la 6 pentru fiecare locație: 1 Bun, 2 Acceptabil, 3 Moderat, 4 Rău, 5 Foarte rău, 6 Extrem de rău, plus `~` date insuficiente și `-` date lipsă.
- Un scor zecimal (de exemplu 3.2) estimat din stațiile cele mai apropiate, cu poluantul care contează cel mai mult.
- Ultimele 7 zile și tendința (s-a îmbunătățit, la fel, s-a înrăutățit).
- Harta tuturor stațiilor din România; un clic pe o stație deschide indicii, informațiile și graficele ei.
- Grafic al evoluției scorului (24 de ore sau 7 zile) la un clic pe scor.
- Interfață în română și engleză.

<p>
  <img src="images/summary-card.png" width="300" alt="Cardul rezumat pentru o locație" />
  <img src="images/summary-card-locations.png" width="300" alt="Cardul rezumat pentru mai multe locații" />
</p>
<img src="images/chart.png" width="620" alt="Graficul evoluției scorului pe 7 zile" />

## Cerințe

- Home Assistant **2026.12** sau mai nou (hărțile folosesc harta proprie a Home Assistant).
- Un cont RNMCA API (gratuit, vezi mai jos).

## Obținerea datelor de acces la API

API-ul RNMCA cere un nume de utilizator și o parolă emise de Ministerul Mediului, Apelor și Pădurilor (MMAP).

1. Deschideți pagina oficială: [calitateaer.ro/public/webservice-page](https://www.calitateaer.ro/public/webservice-page/)
2. Trimiteți formularul de cerere. Sunt necesare numele (sau numele firmei), CNP-ul sau CUI-ul, adresa de email, motivul cererii, modulele API dorite, limba datelor (română sau engleză) și acceptarea Termenilor și condițiilor.
3. Așteptați aprobarea. Cererile sunt verificate manual și pot dura până la **10 zile lucrătoare**. Datele de acces sosesc pe email.

Datele de acces sunt personale și netransmisibile. Detalii în [TERMS_AND_CONDITIONS.md](TERMS_AND_CONDITIONS.md).

## Instalare

### Din Marketplace (Home Assistant 2026.11 și mai nou)

1. **Configurare → Marketplace → Adaugă din link**, introduceți `HomeRiz/CalitateAer` și alegeți tipul **Integrare**.
2. Instalați **Calitate Aer** și reporniți Home Assistant.

### Manual

1. Copiați folderul `custom_components/calitateaer` în folderul `custom_components` din configurația Home Assistant.
2. Reporniți Home Assistant.

## Configurare

**Configurare → Dispozitive și servicii → Adaugă integrare → Calitate Aer**

1. **Cont RNMCA:** numele de utilizator și parola.
2. **Locații:**
   - **Locație:** alegeți locații existente în Home Assistant (zone, persoane, telefoane). Acasă este deja selectată. Cu butonul de adăugare de sub listă puteți alege oricâte.
   - **Adaugă o locație nouă:** bifați și apăsați Trimite pentru a adăuga un loc care nu există în Home Assistant, prin **coordonate GPS** sau printr-un **punct pe hartă**. După salvare reveniți pe aceeași pagină, cu alegerile păstrate și locația nouă bifată.
3. Apăsați **Trimite** ca să terminați.

**Opțiuni** (rotița integrării): raza de căutare (implicit fără limită), afișarea hărții complete în bara laterală, limita pentru aer curat (Bun, Acceptabil sau Moderat), un senzor de temperatură de afară sau o entitate meteo (opțional) și temperaturile sub și peste care sfatul devine aerisire scurtă (implicit 10 °C și 28 °C).

## Locații

Fiecare locație salvată primește senzorii ei și apare pe hartă. Pe pagina integrării, butonul **Adaugă locație** oferă trei variante: o locație existentă în Home Assistant, coordonate GPS sau un punct pe hartă. O persoană sau un telefon urmează poziția GPS, iar scorul se recalculează la mutare fără apeluri noi către API.

<p>
  <img src="images/add-location.png" width="400" alt="Meniul Adaugă locație" />
  <img src="images/add-location-map.png" width="300" alt="Adăugarea unei locații cu un punct pe hartă" />
</p>

## Carduri

Toate apar în lista **Adaugă card** a oricărui panou de control:

| Card | Ce arată |
|---|---|
| **Calitate Aer rezumat** | Scorul, ce îl influențează și ultimele 3 zile, pentru una sau mai multe locații. Clic pe scor pentru grafic. În setările cardului alegeți locații salvate, salvați una nouă sau introduceți coordonate calculate pe loc, fără să fie salvate. |
| **Calitate Aer hartă** | Harta stațiilor, cu culoarea notei și codul stației; clic pe o stație pentru detalii. |
| **Calitate Aer hartă completă** | Harta completă cu panoul de detalii al stației. Potrivită pentru o vizualizare goală de tip **Panou**. |

Harta completă este disponibilă și ca pagină în bara laterală (**Calitate Aer**), dacă opțiunea este activă.

<img src="images/card-picker.png" width="700" alt="Cardurile în lista Adaugă card" />

**Setările cardului rezumat:**

<img src="images/card-editor.png" width="700" alt="Setările cardului rezumat" />

**Harta:**

<img src="images/map-card.png" width="420" alt="Cardul hartă" />

**Harta completă, cu detaliile unei stații:**

<img src="images/full-map.png" alt="Harta completă cu panoul stației" />

<p>
  <img src="images/station-details.png" width="420" alt="Indicii unei stații" />
  <img src="images/station-charts.png" width="420" alt="Graficele unei stații" />
</p>

## Senzori

Pentru fiecare locație:

| Senzor | Ce este |
|---|---|
| **Calitatea aerului** | Nota generală. Atributele conțin scorul, stațiile folosite, poluanții și ultimele zile. |
| **Tendința calității aerului** | S-a îmbunătățit, la fel sau s-a înrăutățit: azi față de ieri. |
| **PM2.5, PM10, NO2, O3, SO2** | Valoarea estimată a poluantului pentru locație. Atributele arată stațiile și ponderea fiecăreia. |
| **Aer curat** | Pornit când nota este cel mult limita aleasă (implicit Moderat), oprit când aerul este Rău sau mai prost. Indisponibil când lipsesc datele. |
| **Sfat aerisire** | Deschideți geamurile, Aerisire scurtă (aer curat, dar afară e frig sau cald) sau Țineți geamurile închise. |

Numele senzorilor urmează limba serverului Home Assistant (Configurare → Sistem → General).

<img src="images/sensors.png" width="600" alt="Senzorii unei locații" />

## Automatizări

Senzorul **Aer curat** poate deschide sau închide un geam, porni sau opri o recuperare de căldură, sau trimite o notificare. Exemplu care închide geamul și oprește ventilația când aerul nu mai este curat:

```yaml
alias: Închide geamul când aerul nu e curat
triggers:
  - trigger: state
    entity_id: binary_sensor.acasa_aer_curat
    to: "off"
actions:
  - action: cover.close_cover
    target:
      entity_id: cover.geam_dormitor
  - action: fan.turn_off
    target:
      entity_id: fan.recuperator
```

Cardul rezumat arată și sfatul de aerisire sub scor, de exemplu „Aer curat, aerisiți scurt, afară sunt 3°C”.

## Cum se calculează scorul

1. **Datele:** o dată pe oră integrarea descarcă ultimele valori orare ale tuturor stațiilor RNMCA.
2. **O valoare pe poluant:** pentru fiecare poluant se iau **cele mai apropiate 3 stații care l-au măsurat în ultimele 3 ore** și se face media ponderată cu 1 / distanță². O stație la 3 km contează de 4 ori mai mult decât una la 6 km; sub 1 km se consideră 1 km.
3. **Nota poluantului:** valoarea se încadrează în pragurile oficiale RNMCA (1 până la 6).
4. **Cel mai rău poluant decide:** nota generală este cea mai proastă notă dintre poluanți, ca la RNMCA pentru o stație.
5. **Scorul zecimal:** nota plus cât de departe este valoarea în intervalul notei. Exemplu: pentru PM2.5 nota 3 (Moderat) înseamnă 15 până la 50 µg/m³, deci 23,5 µg/m³ dă **3,24**.

Dacă nicio stație nu are o valoare recentă se afișează nota oficială a celei mai apropiate stații. Ultimele zile sunt notele zilnice ale celei mai apropiate stații folosite, calculate din valorile orare.

## Actualizarea datelor

- Un singur apel pe oră pentru toată rețeaua, în ritmul în care RNMCA publică datele. Nu se repetă apeluri înainte de 55 de minute.
- La prima pornire se încarcă o singură dată ultimele 7 zile.
- Coordonatele introduse în carduri, graficele și locațiile care se mută folosesc datele deja descărcate și nu fac apeluri noi.

## Note legale și despre date

Integrarea respectă [termenii API RNMCA](TERMS_AND_CONDITIONS.md) (originalul: [Termeni și condiții de utilizare RNMCA API](https://www.calitateaer.ro/export/sites/default/.galleries/Legislation/Termeni-si-conditii.pdf_2063068895.pdf)). Vezi și [PRIVACY_POLICY.md](PRIVACY_POLICY.md) și [API.md](API.md).

- **Sursa:** datele provin de la RNMCA (calitateaer.ro), sunt obținute gratuit prin API-ul RNMCA și au caracter **informativ și neoficial**. Versiunea oficială a datelor este disponibilă doar de la MMAP. Fiecare senzor și fiecare hartă afișează această mențiune.
- **Prelucrări făcute de această integrare, nu de RNMCA:** scorul estimat pentru o locație, notele zilnice și tendința.
- **Contul dumneavoastră:** termenii API nu permit partajarea datelor de acces. Fiecare utilizator își cere propriul cont.
- **Nume și iconiță:** proiectul nu este afiliat MMAP, ANPM sau RNMCA. Termenii licențiază doar datele, nu numele sau emblema RNMCA, de aceea proiectul are iconiță proprie și numește RNMCA doar ca sursă a datelor.

## Contribuții

Rapoartele de erori, ideile și pull request-urile sunt binevenite pe [pagina de issues](https://github.com/HomeRiz/CalitateAer/issues).

Publicat sub [licența MIT](LICENSE). Întreținut de [HomeRiz](https://github.com/HomeRiz).
