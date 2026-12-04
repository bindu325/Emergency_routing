import os
import json
import logging
from google import genai

logger = logging.getLogger(__name__)

class GenAIAgent:
    """
    Uses Google Gemini via google-genai SDK to parse 911 dispatch text 
    and generate mission reports.
    """
    def __init__(self):
        # Requires GEMINI_API_KEY environment variable to be set
        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            logger.info("GEMINI_API_KEY not configured; GenAIAgent using deterministic fallback.")
            self.client = None
        else:
            self.client = genai.Client(api_key=api_key)
            
    def parse_911_call(self, text: str) -> dict:
        """
        Parses a natural language 911 dispatch call into structured JSON.
        Expected schema: { "location": str, "severity": int, "incident_type": str }
        """
        if not self.client:
            # Mock parsing for local testing without API key
            return {
                "location": "Downtown Intersection",
                "severity": 8,
                "incident_type": "Multi-vehicle collision"
            }
            
        prompt = f"""
        Extract the location, severity (1-10), and incident type from the following 911 dispatch call.
        Return ONLY valid JSON matching this schema:
        {{
            "location": "extracted location",
            "severity": integer,
            "incident_type": "short description"
        }}
        
        Dispatch Call: {text}
        """
        
        try:
            response = self.client.models.generate_content(
                model='gemini-2.5-flash',
                contents=prompt,
            )
            # Clean up markdown if returned
            result_text = response.text.strip()
            if result_text.startswith("```json"):
                result_text = result_text[7:-3]
            elif result_text.startswith("```"):
                result_text = result_text[3:-3]
                
            return json.loads(result_text)
        except Exception as e:
            logger.error(f"GenAI Parsing Error: {e}")
            return {"location": "Unknown", "severity": 5, "incident_type": "Unknown"}

    def generate_mission_report(self, mission_data: dict) -> str:
        """
        Generates a readable summary report of the completed mission.
        """
        if not self.client:
            return f"Mission complete at {mission_data.get('target')}. Time elapsed: {mission_data.get('duration')}s."
            
        prompt = f"""
        Generate a concise, professional emergency response mission report based on the following data:
        {json.dumps(mission_data, indent=2)}
        """
        try:
            response = self.client.models.generate_content(
                model='gemini-2.5-flash',
                contents=prompt,
            )
            return response.text
        except Exception as e:
            logger.error(f"GenAI Report Error: {e}")
            return "Failed to generate report."
