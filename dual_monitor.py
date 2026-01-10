import os
import time
import logging
import json
import schedule
from datetime import datetime, timedelta
from typing import Dict, List, Set
from dotenv import load_dotenv
import threading

from vinted_scraper import VintedScraper
from discord_notifier import DiscordNotifier

class DualMonitor:
    def __init__(self):
        logging.info("=== DUAL MONITOR START - RALPH LAUREN + STONE ISLAND ===")
        
        # Ralph Lauren Monitor
        load_dotenv('.env')
        self.rl_webhook_url = os.getenv('DISCORD_WEBHOOK_URL')
        self.rl_search_query = os.getenv('SEARCH_QUERY', 'ralph lauren')
        self.rl_max_price = float(os.getenv('MAX_PRICE', '30'))
        self.rl_condition = os.getenv('MIN_CONDITION', 'gut')
        
        # Stone Island Monitor
        load_dotenv('.env.stoneisland')
        self.si_webhook_url = os.getenv('DISCORD_WEBHOOK_URL')
        self.si_search_query = os.getenv('SEARCH_QUERY', 'stone island sweater herren')
        self.si_max_price = float(os.getenv('MAX_PRICE', '50'))
        self.si_condition = os.getenv('MIN_CONDITION', 'sehr gut')
        
        # Gemeinsame Konfiguration
        self.check_interval = 1  # 1 Sekunde für beide
        
        # Initialisierung
        self.scraper = VintedScraper()
        self.rl_notifier = DiscordNotifier(self.rl_webhook_url) if self.rl_webhook_url else None
        self.si_notifier = DiscordNotifier(self.si_webhook_url) if self.si_webhook_url else None
        
        # Speicher für bereits gesehene Artikel
        self.rl_seen_items: Set[str] = set()
        self.si_seen_items: Set[str] = set()
        self.rl_data_file = 'seen_items.json'
        self.si_data_file = 'seen_items_stoneisland.json'
        
        # Statistiken
        self.start_time = datetime.now()
        self.rl_total_found = 0
        self.rl_new_sent = 0
        self.si_total_found = 0
        self.si_new_sent = 0
        
        # Logging konfigurieren
        self._setup_logging()
        
        # Gespeicherte Artikel laden
        self._load_seen_items()
        
        logging.info("Dual Monitor bereit für beide Marken!")
    
    def _setup_logging(self):
        """Konfiguriert das Logging."""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - [DUAL] %(message)s',
            handlers=[
                logging.FileHandler('dual_monitor.log'),
                logging.StreamHandler()
            ]
        )
    
    def _load_seen_items(self):
        """Lädt bereits gesehene Artikel aus beiden JSON-Dateien."""
        try:
            # Ralph Lauren
            if os.path.exists(self.rl_data_file):
                with open(self.rl_data_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.rl_seen_items = set(data.get('seen_items', []))
                logging.info(f"{len(self.rl_seen_items)} Ralph Lauren Artikel geladen")
            
            # Stone Island
            if os.path.exists(self.si_data_file):
                with open(self.si_data_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.si_seen_items = set(data.get('seen_items', []))
                logging.info(f"{len(self.si_seen_items)} Stone Island Artikel geladen")
                
        except Exception as e:
            logging.error(f"Fehler beim Laden der gespeicherten Artikel: {e}")
    
    def _save_seen_items(self):
        """Speichert bereits gesehene Artikel in beide JSON-Dateien."""
        try:
            # Ralph Lauren
            rl_data = {
                'seen_items': list(self.rl_seen_items),
                'last_updated': datetime.now().isoformat()
            }
            with open(self.rl_data_file, 'w', encoding='utf-8') as f:
                json.dump(rl_data, f, ensure_ascii=False, indent=2)
            
            # Stone Island
            si_data = {
                'seen_items': list(self.si_seen_items),
                'last_updated': datetime.now().isoformat()
            }
            with open(self.si_data_file, 'w', encoding='utf-8') as f:
                json.dump(si_data, f, ensure_ascii=False, indent=2)
                
        except Exception as e:
            logging.error(f"Fehler beim Speichern der Artikel: {e}")
    
    def _generate_item_id(self, item: Dict) -> str:
        """Generiert eine eindeutige ID für einen Artikel."""
        return f"{item['link']}_{item['price']}"
    
    def check_ralph_lauren(self):
        """Prüft auf neue Ralph Lauren Artikel."""
        try:
            items = self.scraper.search_items(
                query=self.rl_search_query,
                max_price=self.rl_max_price,
                condition=self.rl_condition,
                country='deutschland'
            )
            
            self.rl_total_found += len(items)
            new_count = 0
            
            for item in items:
                item_id = self._generate_item_id(item)
                if item_id not in self.rl_seen_items:
                    self.rl_seen_items.add(item_id)
                    detailed_info = self.scraper.get_item_details(item['link'])
                    
                    if self.rl_notifier:
                        success = self.rl_notifier.send_item_notification(item, detailed_info)
                        if success:
                            self.rl_new_sent += 1
                            new_count += 1
                            logging.info(f"👕 NEU: Ralph Lauren - {item['title']}")
                    
                    time.sleep(0.5)  # Kurze Pause
            
            if new_count > 0:
                self._save_seen_items()
                logging.info(f"👕 Ralph Lauren: {new_count} neue Artikel gesendet")
                
        except Exception as e:
            logging.error(f"Fehler bei Ralph Lauren Prüfung: {e}")
    
    def check_stone_island(self):
        """Prüft auf neue Stone Island Artikel."""
        try:
            items = self.scraper.search_items(
                query=self.si_search_query,
                max_price=self.si_max_price,
                condition=self.si_condition,
                country='deutschland'
            )
            
            self.si_total_found += len(items)
            new_count = 0
            
            for item in items:
                item_id = self._generate_item_id(item)
                if item_id not in self.si_seen_items:
                    self.si_seen_items.add(item_id)
                    detailed_info = self.scraper.get_item_details(item['link'])
                    
                    if self.si_notifier:
                        success = self.si_notifier.send_item_notification(item, detailed_info)
                        if success:
                            self.si_new_sent += 1
                            new_count += 1
                            logging.info(f"🗿 NEU: Stone Island - {item['title']}")
                    
                    time.sleep(0.5)  # Kurze Pause
            
            if new_count > 0:
                self._save_seen_items()
                logging.info(f"🗿 Stone Island: {new_count} neue Artikel gesendet")
                
        except Exception as e:
            logging.error(f"Fehler bei Stone Island Prüfung: {e}")
    
    def check_both(self):
        """Prüft beide Marken gleichzeitig."""
        logging.info("🔍 Prüfe beide Marken...")
        
        # Beide Checks gleichzeitig ausführen
        rl_thread = threading.Thread(target=self.check_ralph_lauren)
        si_thread = threading.Thread(target=self.check_stone_island)
        
        rl_thread.start()
        si_thread.start()
        
        rl_thread.join()
        si_thread.join()
        
        logging.info("✅ Beide Marken geprüft")
    
    def send_startup_notification(self):
        """Sendet Startbenachrichtigungen an beide Kanäle."""
        # Ralph Lauren
        if self.rl_notifier:
            embed_text = f"""
🚀 **Ralph Lauren Monitor gestartet!**

🔍 **Suche:** {self.rl_search_query}
💰 **Maximalpreis:** €{self.rl_max_price}
✨ **Zustand:** {self.rl_condition}
⏱️ **Intervall:** {self.check_interval} Sekunden

👕 Ralph Lauren Überwachung aktiv!
            """
            
            try:
                from discord_webhook import DiscordEmbed, DiscordWebhook
                
                embed = DiscordEmbed(
                    title="👕 Ralph Lauren Monitor Gestartet",
                    description=embed_text,
                    color="00ff00"
                )
                embed.set_footer(text="Ralph Lauren Monitor | Dual Mode")
                embed.set_timestamp()
                
                webhook = DiscordWebhook(url=self.rl_webhook_url)
                webhook.add_embed(embed)
                webhook.execute()
                
            except Exception as e:
                logging.error(f"Fehler bei Ralph Lauren Startbenachrichtigung: {e}")
        
        # Stone Island
        if self.si_notifier:
            embed_text = f"""
🚀 **Stone Island Monitor gestartet!**

🔍 **Suche:** {self.si_search_query}
💰 **Maximalpreis:** €{self.si_max_price}
✨ **Zustand:** {self.si_condition}
⏱️ **Intervall:** {self.check_interval} Sekunden

🗿 Stone Island Überwachung aktiv!
            """
            
            try:
                from discord_webhook import DiscordEmbed, DiscordWebhook
                
                embed = DiscordEmbed(
                    title="🗿 Stone Island Monitor Gestartet",
                    description=embed_text,
                    color="00ff00"
                )
                embed.set_footer(text="Stone Island Monitor | Dual Mode")
                embed.set_timestamp()
                
                webhook = DiscordWebhook(url=self.si_webhook_url)
                webhook.add_embed(embed)
                webhook.execute()
                
            except Exception as e:
                logging.error(f"Fehler bei Stone Island Startbenachrichtigung: {e}")
    
    def run_continuous(self):
        """Startet das kontinuierliche Dual-Monitoring."""
        # Startbenachrichtigungen senden
        self.send_startup_notification()
        
        # Scheduler einrichten
        schedule.every(self.check_interval).seconds.do(self.check_both)
        
        logging.info("🚀 DUAL MONITOR GESTARTET - Beide Marken aktiv!")
        
        try:
            while True:
                schedule.run_pending()
                time.sleep(0.1)
                
        except KeyboardInterrupt:
            logging.info("🛑 Dual Monitor wird beendet...")
            self._save_seen_items()
            
            # Abschlussbenachrichtigungen
            duration = datetime.now() - self.start_time
            
            # Ralph Lauren Abschluss
            if self.rl_notifier:
                embed_text = f"""
🛑 **Ralph Lauren Monitor beendet**

📊 **Statistiken:**
• Gesamt gefunden: {self.rl_total_found}
• Neue gesendet: {self.rl_new_sent}
• Laufzeit: {str(duration).split('.')[0]}

👕 Bis zum nächsten Mal!
                """
                
                try:
                    from discord_webhook import DiscordEmbed, DiscordWebhook
                    
                    embed = DiscordEmbed(
                        title="👕 Ralph Lauren Monitor Beendet",
                        description=embed_text,
                        color="ff9900"
                    )
                    embed.set_footer(text="Ralph Lauren Monitor | Dual Mode")
                    embed.set_timestamp()
                    
                    webhook = DiscordWebhook(url=self.rl_webhook_url)
                    webhook.add_embed(embed)
                    webhook.execute()
                    
                except Exception as e:
                    logging.error(f"Fehler bei Ralph Lauren Abschluss: {e}")
            
            # Stone Island Abschluss
            if self.si_notifier:
                embed_text = f"""
🛑 **Stone Island Monitor beendet**

📊 **Statistiken:**
• Gesamt gefunden: {self.si_total_found}
• Neue gesendet: {self.si_new_sent}
• Laufzeit: {str(duration).split('.')[0]}

🗿 Bis zum nächsten Mal!
                """
                
                try:
                    from discord_webhook import DiscordEmbed, DiscordWebhook
                    
                    embed = DiscordEmbed(
                        title="🗿 Stone Island Monitor Beendet",
                        description=embed_text,
                        color="ff9900"
                    )
                    embed.set_footer(text="Stone Island Monitor | Dual Mode")
                    embed.set_timestamp()
                    
                    webhook = DiscordWebhook(url=self.si_webhook_url)
                    webhook.add_embed(embed)
                    webhook.execute()
                    
                except Exception as e:
                    logging.error(f"Fehler bei Stone Island Abschluss: {e}")

def main():
    """Hauptfunktion."""
    try:
        monitor = DualMonitor()
        monitor.run_continuous()
            
    except Exception as e:
        logging.error(f"Fataler Fehler: {e}")
        print(f"Fehler: {e}")

if __name__ == "__main__":
    main()
