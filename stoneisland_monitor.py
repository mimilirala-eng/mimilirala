import os
import time
import logging
import json
import schedule
from datetime import datetime, timedelta
from typing import Dict, List, Set
from dotenv import load_dotenv

from vinted_scraper import VintedScraper
from discord_notifier import DiscordNotifier

class StoneIslandMonitor:
    def __init__(self):
        # Umgebungsvariablen laden
        load_dotenv('.env.stoneisland')
        
        # Konfiguration
        self.discord_webhook_url = os.getenv('DISCORD_WEBHOOK_URL')
        self.vinted_base_url = os.getenv('VINTED_BASE_URL', 'https://www.vinted.de')
        self.search_query = os.getenv('SEARCH_QUERY', 'stone island sweater herren')
        self.max_price = float(os.getenv('MAX_PRICE', '50'))
        self.condition = os.getenv('MIN_CONDITION', 'sehr gut')
        self.country = os.getenv('COUNTRY', 'deutschland')
        self.check_interval = int(os.getenv('CHECK_INTERVAL_SECONDS', '1'))
        
        # Initialisierung
        self.scraper = VintedScraper(self.vinted_base_url)
        self.notifier = DiscordNotifier(self.discord_webhook_url) if self.discord_webhook_url else None
        
        # Speicher für bereits gesehene Artikel
        self.seen_items: Set[str] = set()
        self.data_file = 'seen_items_stoneisland.json'
        
        # Logging konfigurieren
        self._setup_logging()
        
        # Startzeit und Statistiken
        self.start_time = datetime.now()
        self.total_items_found = 0
        self.new_items_sent = 0
        
        # Gespeicherte Artikel laden
        self._load_seen_items()
        
        logging.info("Stone Island Monitor gestartet")
        logging.info(f"Suche: {self.search_query}")
        logging.info(f"Maximalpreis: €{self.max_price}")
        logging.info(f"Zustand: {self.condition}")
        logging.info(f"Check-Intervall: {self.check_interval} Sekunden")
    
    def _setup_logging(self):
        """Konfiguriert das Logging."""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - [STONE ISLAND] %(message)s',
            handlers=[
                logging.FileHandler('stoneisland_monitor.log'),
                logging.StreamHandler()
            ]
        )
    
    def _load_seen_items(self):
        """Lädt bereits gesehene Artikel aus der JSON-Datei."""
        try:
            if os.path.exists(self.data_file):
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.seen_items = set(data.get('seen_items', []))
                logging.info(f"{len(self.seen_items)} bereits gesehene Stone Island Artikel geladen")
        except Exception as e:
            logging.error(f"Fehler beim Laden der gespeicherten Artikel: {e}")
    
    def _save_seen_items(self):
        """Speichert bereits gesehene Artikel in der JSON-Datei."""
        try:
            data = {
                'seen_items': list(self.seen_items),
                'last_updated': datetime.now().isoformat()
            }
            with open(self.data_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logging.error(f"Fehler beim Speichern der Artikel: {e}")
    
    def _generate_item_id(self, item: Dict) -> str:
        """Generiert eine eindeutige ID für einen Artikel."""
        return f"{item['link']}_{item['price']}"
    
    def check_for_new_items(self):
        """Prüft auf neue Artikel und sendet Benachrichtigungen."""
        logging.info("Prüfe auf neue Stone Island Artikel...")
        
        try:
            # Artikel suchen
            items = self.scraper.search_items(
                query=self.search_query,
                max_price=self.max_price,
                condition=self.condition,
                country=self.country
            )
            
            self.total_items_found += len(items)
            logging.info(f"{len(items)} Stone Island Artikel gefunden")
            
            new_items = []
            
            for item in items:
                item_id = self._generate_item_id(item)
                
                # Prüfen, ob der Artikel bereits gesehen wurde
                if item_id not in self.seen_items:
                    # Detaillierte Informationen abrufen
                    detailed_info = self.scraper.get_item_details(item['link'])
                    
                    # Als gesehen markieren
                    self.seen_items.add(item_id)
                    new_items.append(item)
                    
                    # Benachrichtigung senden
                    if self.notifier:
                        success = self.notifier.send_item_notification(item, detailed_info)
                        if success:
                            self.new_items_sent += 1
                            logging.info(f"Neuer Stone Island Artikel gesendet: {item['title']}")
                        else:
                            logging.error(f"Fehler beim Senden: {item['title']}")
                    
                    # Kurze Pause zwischen den Benachrichtigungen
                    time.sleep(1)
            
            # Gespeicherte Artikel aktualisieren
            if new_items:
                self._save_seen_items()
                logging.info(f"{len(new_items)} neue Stone Island Artikel gesendet")
            else:
                logging.info("Keine neuen Stone Island Artikel gefunden")
                
        except Exception as e:
            logging.error(f"Fehler bei der Artikelprüfung: {e}")
            if self.notifier:
                self.notifier.send_error_notification(f"Fehler bei der Stone Island Artikelprüfung: {str(e)}")
    
    def send_startup_notification(self):
        """Sendet eine Startbenachrichtigung."""
        if self.notifier:
            embed_text = f"""
🚀 **Stone Island Monitor gestartet!**

🔍 **Suche:** {self.search_query}
💰 **Maximalpreis:** €{self.max_price}
✨ **Zustand:** {self.condition}
🇩🇪 **Land:** {self.country}
⏱️ **Intervall:** {self.check_interval} Sekunden

Ich suche jetzt nach Stone Island Herren Sweatern!
            """
            
            try:
                from discord_webhook import DiscordEmbed, DiscordWebhook
                
                embed = DiscordEmbed(
                    title="🗿 Stone Island Monitor Gestartet",
                    description=embed_text,
                    color="00ff00"
                )
                embed.set_footer(text="Stone Island Monitor | Herren Sweater")
                embed.set_timestamp()
                
                webhook = DiscordWebhook(url=self.discord_webhook_url)
                webhook.add_embed(embed)
                response = webhook.execute()
                
                if response.status_code == 200:
                    logging.info("✅ Stone Island Startbenachrichtigung erfolgreich gesendet!")
                else:
                    logging.error(f"❌ Stone Island Startbenachrichtigung fehlgeschlagen: {response.status_code}")
                
            except Exception as e:
                logging.error(f"Fehler beim Senden der Startbenachrichtigung: {e}")
    
    def send_daily_summary(self):
        """Sendet eine tägliche Zusammenfassung."""
        if self.notifier:
            duration = datetime.now() - self.start_time
            duration_hours = duration.total_seconds() / 3600
            
            self.notifier.send_summary_notification(
                total_items=self.total_items_found,
                new_items=self.new_items_sent,
                duration_minutes=int(duration.total_seconds() / 60)
            )
    
    def run_once(self):
        """Führt eine einmalige Prüfung durch."""
        self.check_for_new_items()
    
    def run_continuous(self):
        """Startet das kontinuierliche Monitoring."""
        # Startbenachrichtigung senden
        self.send_startup_notification()
        
        # Scheduler einrichten
        schedule.every(self.check_interval).seconds.do(self.check_for_new_items)
        schedule.every().day.at("08:00").do(self.send_daily_summary)
        schedule.every().day.at("20:00").do(self.send_daily_summary)
        
        logging.info("Kontinuierliches Stone Island Monitoring gestartet")
        
        try:
            while True:
                schedule.run_pending()
                time.sleep(0.1)  # Alle 100ms prüfen für bessere Performance
                
        except KeyboardInterrupt:
            logging.info("Stone Island Monitor wird beendet...")
            self._save_seen_items()
            
            # Abschlussbenachrichtigung
            if self.notifier:
                duration = datetime.now() - self.start_time
                embed_text = f"""
🛑 **Stone Island Monitor beendet**

📊 **Statistiken:**
• Gesamt gefundene Artikel: {self.total_items_found}
• Neue Artikel gesendet: {self.new_items_sent}
• Laufzeit: {str(duration).split('.')[0]}

Bis zum nächsten Mal!
                """
                
                try:
                    from discord_webhook import DiscordEmbed, DiscordWebhook
                    
                    embed = DiscordEmbed(
                        title="Stone Island Monitor Beendet",
                        description=embed_text,
                        color="ff9900"
                    )
                    embed.set_footer(text="Stone Island Monitor | Herren Sweater")
                    embed.set_timestamp()
                    
                    webhook = DiscordWebhook(url=self.discord_webhook_url)
                    webhook.add_embed(embed)
                    webhook.execute()
                    
                except Exception as e:
                    logging.error(f"Fehler beim Senden der Abschlussbenachrichtigung: {e}")

def main():
    """Hauptfunktion."""
    try:
        monitor = StoneIslandMonitor()
        
        # Prüfen, ob ein Kommandozeilenargument übergeben wurde
        import sys
        if len(sys.argv) > 1 and sys.argv[1] == '--once':
            monitor.run_once()
        else:
            monitor.run_continuous()
            
    except Exception as e:
        logging.error(f"Fataler Fehler: {e}")
        print(f"Fehler: {e}")

if __name__ == "__main__":
    main()
