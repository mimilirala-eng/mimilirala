import requests
import json
from typing import Dict, List, Optional
import logging
from discord_webhook import DiscordEmbed, DiscordWebhook
import io
from PIL import Image
import urllib.request

class DiscordNotifier:
    def __init__(self, webhook_url: str):
        self.webhook_url = webhook_url
        self.session = requests.Session()
        
    def send_item_notification(self, item_data: Dict, detailed_info: Optional[Dict] = None) -> bool:
        """
        Sendet eine Benachrichtigung für einen neuen Artikel an Discord.
        
        Args:
            item_data: Basisinformationen zum Artikel
            detailed_info: Detaillierte Informationen (optional)
            
        Returns:
            True bei Erfolg, False bei Fehler
        """
        try:
            # Embed erstellen
            embed = DiscordEmbed(
                title=f"🔍 NEU: {item_data['title']}",
                url=item_data['link'],
                color="00ff00"  # Grüne Farbe für neue Artikel
            )
            
            # Preis und Zustand
            embed.add_embed_field(
                name="💰 Preis",
                value=item_data['price_text'],
                inline=True
            )
            
            if item_data['condition']:
                embed.add_embed_field(
                    name="✨ Zustand",
                    value=item_data['condition'].title(),
                    inline=True
                )
            
            # Verkäufer-Bewertung
            rating_text = item_data.get('rating', '') or (detailed_info.get('rating') if detailed_info else '')
            if rating_text:
                embed.add_embed_field(
                    name="⭐ Verkäufer-Bewertung",
                    value=rating_text,
                    inline=True
                )
            
            if item_data['size']:
                embed.add_embed_field(
                    name="📏 Größe",
                    value=item_data['size'],
                    inline=True
                )
            
            if item_data['seller']:
                embed.add_embed_field(
                    name="👤 Verkäufer",
                    value=item_data['seller'],
                    inline=True
                )
            
            # Standort aus detaillierten Informationen
            if detailed_info and detailed_info.get('location'):
                embed.add_embed_field(
                    name="📍 Standort",
                    value=detailed_info['location'],
                    inline=True
                )
            
            # Beschreibung (aus item_data oder detailed_info)
            description = item_data.get('description', '') or (detailed_info.get('description') if detailed_info else '')
            if description:
                if len(description) > 1000:
                    description = description[:1000] + "...\n\n*(Beschreibung gekürzt - [Link zum Artikel](" + item_data['link'] + ") für vollständige Beschreibung)*"
                embed.add_embed_field(
                    name="📝 Beschreibung",
                    value=description,
                    inline=False
                )
            
            # Thumbnail setzen
            if item_data.get('image_url'):
                embed.set_thumbnail(url=item_data['image_url'])
            
            # Footer mit Zeitstempel
            embed.set_footer(text="Vinted Monitor | Ralph Lauren Herren Pullover")
            embed.set_timestamp()
            
            # Webhook erstellen und senden
            webhook = DiscordWebhook(url=self.webhook_url)
            webhook.add_embed(embed)
            
            # Versuchen, das Bild direkt anzuhängen
            if item_data.get('image_url'):
                try:
                    image_response = requests.get(item_data['image_url'], timeout=10)
                    if image_response.status_code == 200:
                        # Bild als Datei anhängen
                        webhook.add_file(file=image_response.content, filename='item_image.jpg')
                except Exception as img_error:
                    logging.warning(f"Konnte Bild nicht anhängen: {img_error}")
            
            response = webhook.execute()
            return response.status_code == 200
            
        except Exception as e:
            logging.error(f"Fehler beim Senden der Discord-Benachrichtigung: {e}")
            return False
    
    def send_multiple_items(self, items: List[Dict]) -> int:
        """
        Sendet mehrere Artikel in einer Nachricht.
        
        Args:
            items: Liste von Artikeln
            
        Returns:
            Anzahl der erfolgreich gesendeten Artikel
        """
        success_count = 0
        
        # Begrenzung auf 10 Artikel pro Nachricht
        for i, item in enumerate(items[:10]):
            try:
                embed = DiscordEmbed(
                    title=f"{i+1}. {item['title']}",
                    url=item['link'],
                    color="ffff00"  # Gelbe Farbe für Übersicht
                )
                
                embed.add_embed_field(
                    name="💰 Preis",
                    value=item['price_text'],
                    inline=True
                )
                
                if item['size']:
                    embed.add_embed_field(
                        name="📏 Größe",
                        value=item['size'],
                        inline=True
                    )
                
                if item.get('image_url'):
                    embed.set_thumbnail(url=item['image_url'])
                
                embed.set_footer(text="Vinted Monitor | Mehrere neue Artikel")
                
                webhook = DiscordWebhook(url=self.webhook_url)
                webhook.add_embed(embed)
                
                response = webhook.execute()
                if response.status_code == 200:
                    success_count += 1
                    
            except Exception as e:
                logging.error(f"Fehler beim Senden von Artikel {i+1}: {e}")
        
        return success_count
    
    def send_error_notification(self, error_message: str) -> bool:
        """
        Sendet eine Fehlerbenachrichtigung an Discord.
        
        Args:
            error_message: Die Fehlermeldung
            
        Returns:
            True bei Erfolg, False bei Fehler
        """
        try:
            embed = DiscordEmbed(
                title="⚠️ Vinted Monitor Fehler",
                description=error_message,
                color="ff0000"  # Rote Farbe für Fehler
            )
            
            embed.set_footer(text="Vinted Monitor | System")
            embed.set_timestamp()
            
            webhook = DiscordWebhook(url=self.webhook_url)
            webhook.add_embed(embed)
            
            response = webhook.execute()
            return response.status_code == 200
            
        except Exception as e:
            logging.error(f"Fehler beim Senden der Fehlerbenachrichtigung: {e}")
            return False
    
    def send_summary_notification(self, total_items: int, new_items: int, duration_minutes: int) -> bool:
        """
        Sendet eine Zusammenfassungsbenachrichtigung.
        
        Args:
            total_items: Gesamtzahl der gefundenen Artikel
            new_items: Anzahl der neuen Artikel
            duration_minutes: Dauer der Überwachung in Minuten
            
        Returns:
            True bei Erfolg, False bei Fehler
        """
        try:
            embed = DiscordEmbed(
                title="📊 Vinted Monitor Zusammenfassung",
                color="0099ff"  # Blaue Farbe für Zusammenfassung
            )
            
            embed.add_embed_field(
                name="🔍 Gefundene Artikel",
                value=str(total_items),
                inline=True
            )
            
            embed.add_embed_field(
                name="🆕 Neue Artikel",
                value=str(new_items),
                inline=True
            )
            
            embed.add_embed_field(
                name="⏱️ Überwachungszeit",
                value=f"{duration_minutes} Minuten",
                inline=True
            )
            
            embed.set_footer(text="Vinted Monitor | Ralph Lauren Herren Pullover")
            embed.set_timestamp()
            
            webhook = DiscordWebhook(url=self.webhook_url)
            webhook.add_embed(embed)
            
            response = webhook.execute()
            return response.status_code == 200
            
        except Exception as e:
            logging.error(f"Fehler beim Senden der Zusammenfassung: {e}")
            return False
