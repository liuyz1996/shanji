// The reference HTML and frozen demonstration have their own checks.
export default [
  // Audited third-party distribution: pinned by tools/runtime_assets.py.
  {ignores: ['ui/shared/vendor/pinyin-pro.min.js']},
  {
    files: ['ui/**/*.js'],
    languageOptions: {ecmaVersion: 2022, sourceType: 'script'},
    rules: {
      'no-eval': 'error',
      'no-implied-eval': 'error',
      'no-debugger': 'error',
      'no-dupe-keys': 'error',
      'no-duplicate-case': 'error',
      'no-unreachable': 'error',
      'no-cond-assign': 'error',
      'no-unsafe-optional-chaining': 'error',
      'no-var': 'error',
      'no-unused-vars': ['error', {args: 'after-used'}],
    },
  },
  {
    files: ['ui/review.js', 'ui/discovery.js', 'ui/dates.js', 'ui/folders.js'],
    languageOptions: {
      globals: {
        window:'readonly', document:'readonly', requestAnimationFrame:'readonly',
        Event:'readonly', MutationObserver:'readonly', URL:'readonly', Element:'readonly',
        items:'readonly', list:'readonly', scope:'readonly', projectName:'readonly',
        shelf:'readonly', popup:'readonly', drop:'readonly', card:'readonly', search:'readonly',
        dialog:'readonly', detail:'readonly', picker:'readonly', ic:'readonly', act:'readonly',
        Option:'readonly', norm:'readonly', initials:'readonly', projects:'readonly',
        selected:'readonly', queued:'readonly', pinnedIds:'readonly', usedIds:'readonly',
        stop:'readonly', putMany:'readonly',
        editTask:'writable', quickActive:'readonly', menu:'readonly',
      },
    },
    rules: {
      'no-undef': 'error',
      'no-implicit-globals': 'error',
      'no-magic-numbers': ['error', {ignore:[-1,0,1,2], ignoreArrayIndexes:true}],
      'no-param-reassign': ['error', {props:false}],
      'curly': 'error',
      'indent': ['error', 2, {SwitchCase:1}],
      'semi': ['error', 'always'],
      'camelcase': 'error',
      'max-lines-per-function': ['error',{max:100,skipBlankLines:true,skipComments:true}],
      'complexity': ['error',20],
    },
  },
];
