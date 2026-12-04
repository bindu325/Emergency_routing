"""
GenAI Traffic Analyzer.
Uses Gemini (or Ollama fallback) to analyze complex traffic situations and explain them to dispatchers.
"""
import os
import logging
try:
    from google import genai
    from google.genai import types
except ImportError:
    genai = None

logger = logging.getLogger(__name__)

class GenAIAnalyzer:
    def __init__(self, use_ollama=False):
        self.use_ollama = use_ollama
        self.api_key = os.environ.get("GEMINI_API_KEY")
        
        if not self.use_ollama and self.api_key and genai:
            self.client = genai.Client(api_key=self.api_key)
        else:
            self.client = None
            if not self.use_ollama:
                logger.info("GEMINI_API_KEY not configured; GenAIAnalyzer falling back to local analyzer/Ollama.")
                self.use_ollama = True

    def analyze_traffic_state(self, vehicles, signals, congestion_zones, emergency_vehicle_id):
        """
        Analyzes the current traffic state and provides a natural language summary.
        """
        prompt = self._build_prompt(vehicles, signals, congestion_zones, emergency_vehicle_id)
        
        if not self.use_ollama and self.client:
            return self._call_gemini(prompt)
        else:
            return self._call_ollama(prompt)
            
    def _build_prompt(self, vehicles, signals, congestion_zones, ev_id):
        ev_data = next((v for v in vehicles if v["id"] == ev_id), None)
        
        prompt = f"""
You are an expert AI dispatcher assistant for the Intelligent Emergency Vehicle Routing System.
Analyze the following traffic state and provide a brief, professional summary (max 3 sentences) 
of the situation for the human dispatcher.

Emergency Vehicle: {ev_id}
Current Location (Edge): {ev_data['edge_id'] if ev_data else 'Unknown'}
Speed: {ev_data['speed'] if ev_data else 0:.2f} m/s

Congestion Zones Ahead: {', '.join(congestion_zones) if congestion_zones else 'None'}
Total Vehicles in network: {len(vehicles)}

Focus on whether the emergency vehicle is impeded and if rerouting or green corridors are necessary.
        """
        return prompt.strip()

    def _call_gemini(self, prompt):
        try:
            response = self.client.models.generate_content(
                model='gemini-2.5-flash',
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.2,
                ),
            )
            return response.text
        except Exception as e:
            logger.error(f"Gemini API error: {e}")
            return "Analysis currently unavailable due to API error."

    def _call_ollama(self, prompt):
        """Fallback to local Ollama inference."""
        try:
            import requests
            response = requests.post(
                "http://localhost:11434/api/generate",
                json={
                    "model": "llama3",
                    "prompt": prompt,
                    "stream": False
                },
                timeout=5
            )
            response.raise_for_status()
            return response.json().get("response", "Analysis unavailable.")
        except Exception as e:
            logger.error(f"Ollama fallback error: {e}")
            return "Both Gemini and Ollama backends are unavailable. The emergency vehicle is currently being routed automatically."
