function odeSolve(p)
  % solves a classic ordinary differential equation with ode45 and plots the solution
  switch p.model
    case 'decay'
      f = @(t, y) -p.rate * y; y0 = 1; names = {'amount'};
    case 'logistic'
      f = @(t, y) p.rate * y .* (1 - y / 10); y0 = 0.5; names = {'population'};
    case 'oscillator'
      f = @(t, y) [y(2); -p.rate ^ 2 * y(1)]; y0 = [1; 0]; names = {'position', 'velocity'};
    otherwise
      f = @(t, y) [-p.rate * y(1) * y(2); p.rate * y(1) * y(2) - 0.1 * y(2); 0.1 * y(2)];
      y0 = [0.99; 0.01; 0]; names = {'susceptible', 'infected', 'recovered'};
  end
  [t, Y] = ode45(f, [0 p.tEnd], y0);
  figure; plot(t, Y, 'LineWidth', 2); grid on; xlabel('t'); legend(names{:});
  title(['ODE model: ' p.model]);
  fprintf('value(s) at t = %g: %s\n', p.tEnd, mat2str(Y(end, :), 4));
end
