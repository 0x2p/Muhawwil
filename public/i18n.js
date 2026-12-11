'use strict';
const appLanguage = document.documentElement.lang === 'en' ? 'en' : 'ar';
const messages = window.muhawwilEnglish || {};
function translateUI(source) {
 if (appLanguage !== 'en' || typeof source !== 'string') return source;
 const key = source.trim();
 if (!key || !Object.hasOwn(messages, key)) return source;
 const start = source.indexOf(key);
 return source.slice(0,start) + messages[key] + source.slice(start+key.length);
}
function localeTag() { return appLanguage === 'en' ? 'en-US' : 'ar-SA'; }
if (appLanguage === 'en') {
 const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
 while (walker.nextNode()) walker.currentNode.data = translateUI(walker.currentNode.data);
 for (const element of document.querySelectorAll('[aria-label], [title], [alt], [placeholder], meta[name="description"]')) {
  for (const attr of ['aria-label', 'title', 'alt', 'placeholder', 'content']) {
   if (element.hasAttribute(attr)) element.setAttribute(attr, translateUI(element.getAttribute(attr)));
  }
 }
}
