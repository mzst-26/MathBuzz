function la_main(name)
  % runs one template with the params in params.json, then saves every open figure as a png
  p = jsondecode(fileread('params.json'));
  try
    pkg load statistics
  catch
  end
  set(0, 'defaultfigurevisible', 'off');
  feval(name, p);
  figs = sort(findall(0, 'type', 'figure'));
  for i = 1:numel(figs)
    print(figs(i), fullfile('out', sprintf('figure%d.png', i)), '-dpng', '-r110');
  end
end
