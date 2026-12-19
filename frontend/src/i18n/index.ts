import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import en from "./en.json";
import mr from "./mr.json";

const STORAGE_KEY = "eknath_lang";

export function getSavedLanguage(): "en" | "mr" {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved === "mr" || saved === "en") return saved;
  } catch {
    // ignore storage errors
  }
  return "en";
}

export function setAppLanguage(lang: "en" | "mr") {
  void i18n.changeLanguage(lang);
  try {
    localStorage.setItem(STORAGE_KEY, lang);
  } catch {
    // ignore
  }
  if (typeof document !== "undefined") {
    document.documentElement.lang = lang === "mr" ? "mr" : "en";
  }
}

void i18n.use(initReactI18next).init({
  resources: {
    en: { translation: en },
    mr: { translation: mr },
  },
  lng: getSavedLanguage(),
  fallbackLng: "en",
  interpolation: { escapeValue: false },
});

export default i18n;
