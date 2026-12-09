// Lanka Lens — site settings
//
// Set this to the public link of the Telegram channel the digest posts to,
// e.g. 'https://t.me/lankalens_digest'. While it's empty, the Telegram
// buttons are hidden so visitors never hit a dead bot.
const TELEGRAM_CHANNEL_URL = '';

document.querySelectorAll('[data-telegram]').forEach(el => {
  if (TELEGRAM_CHANNEL_URL) {
    el.href = TELEGRAM_CHANNEL_URL;
  } else {
    el.style.display = 'none';
  }
});
