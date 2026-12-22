import '@testing-library/jest-dom/vitest'

// jsdom has no layout, so it leaves this out.
Element.prototype.scrollIntoView = () => {}
