# mLinkTV IPTV Panel

Moderni IPTV panel s ugrađenim sustavom za **one-click nadogradnju putem GitHuba**.


<img width="1439" height="654" alt="promo" src="https://github.com/user-attachments/assets/1ff7be37-2e8b-4cad-b581-5344a1deab2a" />


## Preduvjeti
* Ubuntu server / računalo (preporučeno Ubuntu 22.04 ili 24.04)
* Instaliran `git`, `python3` i `python3-pip` (ili `venv`)
* Pristup repozitoriju `miropu/mlinktv-panel` (SSH ključ ili token)

## 1. Instalacija na novo računalo / server

Poveži se na server putem terminala i pokreni:

```bash
# 1. Ažuriranje sustava i instalacija alata
sudo apt update && sudo apt install -y git python3 python3-pip python3-venv

# 2. Kloniranje repozitorija u /opt/iptvpanel
sudo mkdir -p /opt
cd /opt
sudo git clone git@github.com:miropu/mlinktv-panel.git iptvpanel
cd /opt/iptvpanel

# 3. (Opcionalno) Instalacija Python biblioteka
pip3 install flask requests
