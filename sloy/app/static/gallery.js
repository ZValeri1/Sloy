const detail = document.querySelector('#gallery-detail');
const lightbox = document.querySelector('#gallery-lightbox');
const fullPhoto = lightbox.querySelector('img');

detail.addEventListener('click', () => {
  fullPhoto.src = detail.querySelector('img').src;
  lightbox.showModal();
});
