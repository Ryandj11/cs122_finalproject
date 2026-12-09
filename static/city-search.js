function setupCitySearch(container) {
    const input = container.querySelector('.city-query');
    const token = container.querySelector('.city-token');
    const list = container.querySelector('.city-matches');
    const status = container.querySelector('.city-status');

    let timer;
    let request;
    let activeIndex = -1;

    function closeSuggestions() {
        list.hidden = true;
        list.replaceChildren();
        status.hidden = true;
        input.setAttribute('aria-expanded', 'false');
        input.removeAttribute('aria-activedescendant');
        activeIndex = -1;
    }

    function cancelSearch() {
        window.clearTimeout(timer);
        request?.abort();
        closeSuggestions();
    }

    function showStatus(message) {
        status.hidden = false;
        status.textContent = message;
    }

    function chooseCity(city) {
        input.value = city.label;
        token.value = city.token;
        input.setCustomValidity('');
        cancelSearch();
    }

    function showMatches(cities) {
        cities.forEach((city, index) => {
            const option = document.createElement('li');
            option.id = `${list.id}-${index}`;
            option.setAttribute('role', 'option');
            option.setAttribute('aria-selected', 'false');
            option.textContent = city.label;
            option.addEventListener('click', () => chooseCity(city));
            list.append(option);
        });

        list.hidden = false;
        input.setAttribute('aria-expanded', 'true');
        showStatus(`${cities.length} ${cities.length === 1 ? 'match' : 'matches'} found.`);
        status.classList.add('visually-hidden');
    }

    async function search(query) {
        const controller = new AbortController();
        request = controller;
        status.classList.remove('visually-hidden');
        showStatus('Searching…');

        const url = new URL(container.dataset.searchUrl, window.location.href);
        url.searchParams.set('q', query);

        try {
            const response = await fetch(url, { signal: controller.signal });
            const data = await response.json();
            if (controller.signal.aborted) {
                return;
            }

            if (!response.ok) {
                showStatus(data.error || 'City search is unavailable.');
            } else if (data.cities.length === 0) {
                showStatus('No matching cities found.');
            } else {
                showMatches(data.cities);
            }
        } catch {
            if (!controller.signal.aborted) {
                showStatus('City search is unavailable. Try again in a moment.');
            }
        } finally {
            if (request === controller) {
                request = undefined;
            }
        }
    }

    function scheduleSearch() {
        cancelSearch();
        const query = input.value.trim();
        if (query.length >= 2 && !token.value) {
            timer = window.setTimeout(() => search(query), 250);
        }
    }

    function moveSelection(step) {
        const options = list.children;
        if (activeIndex >= 0) {
            options[activeIndex].setAttribute('aria-selected', 'false');
        } else if (step < 0) {
            activeIndex = 0;
        }

        activeIndex = (activeIndex + step + options.length) % options.length;
        const option = options[activeIndex];
        option.setAttribute('aria-selected', 'true');
        input.setAttribute('aria-activedescendant', option.id);
        option.scrollIntoView({ block: 'nearest' });
    }

    input.addEventListener('input', () => {
        token.value = '';
        input.setCustomValidity('');
        scheduleSearch();
    });
    input.addEventListener('focus', scheduleSearch);
    input.addEventListener('blur', cancelSearch);

    list.addEventListener('mousedown', event => event.preventDefault());

    input.addEventListener('keydown', event => {
        if (event.key === 'Escape') {
            cancelSearch();
        } else if (!list.hidden && ['ArrowDown', 'ArrowUp'].includes(event.key)) {
            event.preventDefault();
            moveSelection(event.key === 'ArrowDown' ? 1 : -1);
        } else if (event.key === 'Enter' && activeIndex >= 0) {
            event.preventDefault();
            list.children[activeIndex].click();
        }
    });
}

const weatherForm = document.querySelector('#weather-form');
const citySearches = weatherForm.querySelectorAll('.city-search');
citySearches.forEach(setupCitySearch);

const submitButton = weatherForm.querySelector('button[type="submit"]');
const submitLabel = submitButton.textContent;

weatherForm.addEventListener('submit', event => {
    for (const container of citySearches) {
        if (!container.querySelector('.city-token').value) {
            event.preventDefault();
            const input = container.querySelector('.city-query');
            input.setCustomValidity('Choose a city from the search results.');
            input.reportValidity();
            return;
        }
    }

    submitButton.disabled = true;
    submitButton.textContent = 'Getting weather…';
});

window.addEventListener('pageshow', () => {
    submitButton.disabled = false;
    submitButton.textContent = submitLabel;
});
