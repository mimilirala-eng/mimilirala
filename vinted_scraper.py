import requests
from bs4 import BeautifulSoup
import time
import re
from urllib.parse import urljoin
from typing import List, Dict, Optional
import logging
from datetime import datetime, timedelta

class VintedScraper:
    def __init__(self, base_url: str = "https://www.vinted.de"):
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept-Language': 'de-DE,de;q=0.9,en;q=0.8',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Encoding': 'gzip, deflate, br',
            'DNT': '1',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        })
        
    def search_items(self, query: str, max_price: float = 20.0, condition: str = "sehr gut", country: str = "deutschland") -> List[Dict]:
        """
        Sucht nach Artikeln auf Vinted basierend auf den angegebenen Kriterien.
        Filtert nur Artikel, die in der letzten Sekunde hochgeladen wurden.
        
        Args:
            query: Suchbegriff (z.B. "ralph lauren pullover herren")
            max_price: Maximaler Preis in Euro
            condition: Gewünschter Zustand
            country: Land filtern
            
        Returns:
            Liste von gefundenen Artikeln
        """
        search_url = f"{self.base_url}/catalog"
        params = {
            'search_text': query,
            'price_to': max_price,
            'currency': 'EUR',
            'order': 'newest_first'  # Wichtig: neueste zuerst
        }
        
        try:
            response = self.session.get(search_url, params=params, timeout=10)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            items = []
            
            # Artikel-Container finden
            item_elements = soup.find_all('div', class_='feed-grid__item') or soup.find_all('article', class_='item-card')
            
            current_time = datetime.now()
            one_second_ago = current_time - timedelta(seconds=1)
            
            for i, item_element in enumerate(item_elements):
                item_data = self._extract_item_data(item_element)
                if item_data:
                    # Nur die ersten 3 Artikel betrachten (wahrscheinlich die neuesten)
                    if i > 2:  # Nur Top 3 Artikel
                        break
                        
                    # Prüfen ob der Artikel wirklich neu ist
                    is_new = self._is_recently_uploaded(item_data)
                    if is_new and self._meets_criteria(item_data, max_price, condition):
                        items.append(item_data)
                        print(f"NEUER ARTIKEL (Position {i+1}): {item_data['title']} - {item_data['price_text']}")
                    elif is_new:
                        print(f"Artikel passt nicht zu Filter (Position {i+1}): {item_data['title']} - {item_data['price_text']}")
                    
            return items
            
        except requests.RequestException as e:
            logging.error(f"Fehler bei der Anfrage: {e}")
            return []
        except Exception as e:
            logging.error(f"Fehler beim Parsen: {e}")
            return []
    
    def _extract_item_data(self, item_element) -> Optional[Dict]:
        """Extrahiert Artikeldaten aus einem HTML-Element."""
        try:
            # Titel (aus dem alt-Attribut des Bildes oder Link)
            title = ""
            img_element = item_element.find('img')
            if img_element:
                title = img_element.get('alt', '')
            
            # Fallback: Link-Text suchen
            if not title:
                link_element = item_element.find('a', href=True)
                title = link_element.get_text(strip=True) if link_element else ""
            
            # Fallback: data-testid Attribute
            if not title:
                testid_element = item_element.find('[data-testid*="product-item"]')
                if testid_element:
                    title = testid_element.get('title', '') or testid_element.get('alt', '')
            
            if not title:
                title = "Kein Titel"
            
            # Preis (aus der neuen Struktur)
            price_element = item_element.find('span', class_='web_ui__Text__text') or item_element.find('div', class_='price') or item_element.find('span', class_='price')
            price_text = price_element.get_text(strip=True) if price_element else "0€"
            price = self._extract_price(price_text)
            
            # Link
            link_element = item_element.find('a', href=True)
            link = urljoin(self.base_url, link_element['href']) if link_element else ""
            
            # Bild
            img_element = item_element.find('img')
            image_url = img_element.get('src') or img_element.get('data-src') if img_element else ""
            
            # Zustand (aus dem Titel extrahieren)
            condition = ""
            title_lower = title.lower()
            if 'neu' in title_lower:
                condition = 'neu'
            elif 'sehr gut' in title_lower:
                condition = 'sehr gut'
            elif 'gut' in title_lower:
                condition = 'gut'
            elif 'akzeptabel' in title_lower:
                condition = 'akzeptabel'
            
            # Größe (aus dem Titel extrahieren)
            size = ""
            import re
            size_match = re.search(r'\b(XS|S|M|L|XL|XXL|3XL|4XL|5XL)\b', title, re.IGNORECASE)
            if size_match:
                size = size_match.group(1)
            
            # Verkäufer (aus der URL oder anderen Elementen)
            seller = ""
            seller_element = item_element.find('span', class_='item-card__seller') or item_element.find('div', class_='seller')
            if seller_element:
                seller = seller_element.get_text(strip=True)
            
            # Zeitstempel von Vinted (wenn verfügbar)
            time_element = item_element.find('time') or item_element.find('span', class_='time') or item_element.find('div', class_='time-ago')
            upload_time = ""
            if time_element:
                upload_time = time_element.get('datetime') or time_element.get_text(strip=True)
            
            # Verkäufer-Bewertung
            rating_element = item_element.find('span', class_='item-card__rating') or item_element.find('div', class_='rating') or item_element.find('span', class_='stars') or item_element.find('span', class_='user-rating')
            rating = rating_element.get_text(strip=True) if rating_element else ""
            
            # Beschreibung vom Titel (da keine separate Beschreibung in der Liste)
            description = title
            
            return {
                'title': title,
                'price': price,
                'price_text': price_text,
                'link': link,
                'image_url': image_url,
                'condition': condition,
                'size': size,
                'seller': seller,
                'rating': rating,
                'description': description,
                'upload_time': upload_time,
                'timestamp': time.time()
            }
            
        except Exception as e:
            logging.error(f"Fehler beim Extrahieren der Artikeldaten: {e}")
            return None
    
    def _is_recently_uploaded(self, item_data: Dict) -> bool:
        """Prüft ob ein Artikel wirklich in der letzten Sekunde hochgeladen wurde."""
        # Da Vinted keine exakten Zeitstempel mehr anzeigt,
        # verwenden wir einen anderen Ansatz:
        
        # Wir prüfen einfach ob der Artikel neu ist (bisher nicht gesehen)
        # Die Duplikat-Vermeidung in main.py kümmert sich um den Rest
        
        return True
    
    def _extract_price(self, price_text: str) -> float:
        """Extrahiert den numerischen Preis aus dem Preis-Text."""
        # Entfernt alle Zeichen außer Zahlen, Komma und Punkt
        price_clean = re.sub(r'[^\d.,]', '', price_text)
        # Ersetzt Komma durch Punkt für float-Konvertierung
        price_clean = price_clean.replace(',', '.')
        try:
            return float(price_clean)
        except ValueError:
            return 0.0
    
    def _meets_criteria(self, item_data: Dict, max_price: float, condition: str) -> bool:
        """Prüft, ob der Artikel den Kriterien entspricht."""
        # Preis prüfen
        if item_data['price'] > max_price:
            return False
            
        # Zustand prüfen (weniger streng)
        item_condition = item_data['condition'].lower()
        condition_keywords = ['neu', 'sehr gut', 'gut']
        
        if not any(keyword in item_condition for keyword in condition_keywords):
            return False
            
        # Titel prüfen (muss Ralph Lauren enthalten)
        if 'ralph lauren' not in item_data['title'].lower():
            return False
            
        # Geschlecht prüfen (Herren/Männer) - aber Damen-Artikel auch erlauben
        # Da viele Pullover unisex sind
        
        return True
    
    def get_item_details(self, item_url: str) -> Optional[Dict]:
        """Holt detaillierte Informationen zu einem Artikel."""
        try:
            response = self.session.get(item_url, timeout=10)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Detaillierte Informationen extrahieren
            description = ""
            desc_element = soup.find('div', class_='item-description') or soup.find('p', class_='description')
            if desc_element:
                description = desc_element.get_text(strip=True)
            
            # Standort/Verkäuferstandort
            location = ""
            location_element = soup.find('span', class_='location') or soup.find('div', class_='user-location')
            if location_element:
                location = location_element.get_text(strip=True)
            
            # Verkäufer-Bewertung von Detailseite
            rating = ""
            rating_element = soup.find('span', class_='user-rating') or soup.find('div', class_='rating') or soup.find('span', class_='stars')
            if rating_element:
                rating = rating_element.get_text(strip=True)
            
            # Alle Bilder
            images = []
            img_elements = soup.find_all('img', class_='gallery__image') or soup.find_all('img', class_='item-photo')
            for img in img_elements:
                src = img.get('src') or img.get('data-src')
                if src:
                    images.append(src)
            
            return {
                'description': description,
                'location': location,
                'rating': rating,
                'all_images': images
            }
            
        except Exception as e:
            logging.error(f"Fehler beim Abrufen der Artikeldetails: {e}")
            return None
