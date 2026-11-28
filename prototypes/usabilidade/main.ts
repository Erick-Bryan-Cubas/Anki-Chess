import { mount } from 'svelte';
import '$scss/app.scss';
import ReviewPreview from './ReviewPreview.svelte';
import './review.css';

const target = document.getElementById('review-preview');
if (target) mount(ReviewPreview, { target });
