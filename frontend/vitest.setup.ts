import "@testing-library/jest-dom/vitest";

// Mock scrollIntoView for JSDOM
Element.prototype.scrollIntoView = () => {};
