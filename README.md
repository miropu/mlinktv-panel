

<img width="1439" height="654" alt="login" src="https://github.com/user-attachments/assets/67e9829b-260e-4fc9-a48c-83f3627edb94" />
<img width="1439" height="654" alt="Slika zaslona 2026-12-26 u 20 20 47" src="https://github.com/user-attachments/assets/813c9e5e-a60e-4133-a7ec-de38e9683843" />
# mLinkTV IPTV Panel



## Značajke
- Upravljanje TV kanalima, VOD videotekom, radiom i korisnicima
- **One-click nadogradnja** sustava direktno putem GitHuba
- **Podrška za Plex Media Server (Live TV & DVR)** — panel radi kao mrežni **HDHomeRun tuner** bez potrebe za vanjskim alatima poput xTeVe ili Threadfin
- Podrška za XMLTV EPG vodič

- ## Spajanje na Plex (Live TV & DVR)

1. U Plex Web sučelju otvorite **Settings → Live TV & DVR → Set up Plex DVR**.
2. Odaberite ručni unos mrežne adrese tunera i upišite:
   ```text
   http://IP-ADRESA-PANELA:8000/plex
   ```
   *(ili vašu HTTPS domenu, npr. `https://vasa-domena.tld/plex`)*
3. Kao izvor programskog vodiča odaberite **XMLTV** i zalijepite svoj EPG link iz postavki panela.
4. Spremite postavke i TV kanali će biti dostupni direktno unutar Plex aplikacije.

## Preduvjeti
* Ubuntu server / računalo (preporučeno Ubuntu 22.04 ili 24.04)
* Instaliran `git`, `python3` i `python3-pip` (ili `venv`)
* Pristup repozitoriju `miropu/mlinktv-panel` (SSH ključ ili token)
* Prilagodeno za Raspberry Pi4 I Pi5
* 
## Instalacija (kao root)

### 
## Preduvjeti
- Ubuntu server / računalo (preporučeno Ubuntu 22.04 ili 24.04)
- Pristup repozitoriju `miropu/mlinktv-panel` (SSH ključ ili token ako je repozitorij privatan)
- Login I password za panel http://IP-ADRESA-PANELA:8000/login admin/admin

## Instalacija (kao root)

```bash
apt update && apt install -y git python3-flask python3-requests
cd /opt
git clone https://github.com/miropu/mlinktv-panel.git iptvpanel
cd /opt/iptvpanel

cat <<'EOF' > /etc/systemd/system/iptvpanel.service
[Unit]
Description=mLinkTV IPTV Panel
After=network.target

[Service]
User=root
WorkingDirectory=/opt/iptvpanel
ExecStart=/usr/bin/python3 /opt/iptvpanel/app.py
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now iptvpanel
systemctl status iptvpanel --no-pager
```
