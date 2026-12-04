import 'dotenv/config';
import { GoogleGenAI } from '@google/genai';

const ai = new GoogleGenAI({ apiKey: process.env.GEMINI_API_KEY });

try {
  console.log('Available models:');
  // models.list() returns an async pager, not an array
  for await (const model of await ai.models.list()) {
    console.log(' -', model.name);
  }
} catch (err) {
  console.error('Error:', err.message);
}
