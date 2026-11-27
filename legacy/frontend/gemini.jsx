// api/gemini.js
import { GoogleGenerativeAI } from "@google/generative-ai";

// REMOVED: the API key was read in the browser (process.env.REACT_APP_...), which exposes it
// in the shipped JS bundle. The key is now read only by the backend (backend/app/config.py).
const API_KEY = undefined;
const genAI = new GoogleGenerativeAI(API_KEY);


export const getGeminiResponse = async (prompt) => {
  prompt += "(NOTE : give short descriptive answers only and respond to the text before NOTE)"
  try {
    const model = genAI.getGenerativeModel({ model: "gemini-2.0-flash" });
    const result = await model.generateContent(prompt);
    const response = result.response;
    const text = response.text();
    return text;
  } catch (err) {
    console.error("Gemini API Error:", err);
    return "Oops! Something went wrong while getting the response.";
  }
};
