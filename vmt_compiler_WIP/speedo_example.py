timer_delay = 0.1
eps = 0.001953125

def hdist(dx, dy):
    return (dx**2 + dy**2)**0.5

while True:
    x, y, z = PlayerPosition()
    v = PlayerSpeed()
    t = CurrentTime()

    dx = x - prev_x
    dy = y - prev_y
    dz = z - prev_z
    dt = t - prev_t
    dv = v - prev_v

    dist = hdist(dx, dy)

    if dist <= 100: # not being teled
        total_dist += dist
        timer += dt

    if abs(dv) >= 100: # rocket / jump / bonk
        prev_timer = 0.0
        prev_total_dist = 0.0
        timer = 0.0
        total_dist = 0.0

    if timer > 0.0:
        speedo = (total_dist + prev_total_dist) / (timer + prev_timer)
    
    if timer >= timer_delay:
        prev_timer = timer
        prev_total_dist = total_dist
        total_dist = 0.0
        timer = 0.0

    # If player is not moving in z-direction, then use PlayerSpeed for speedo
    if abs(dz) <= eps:
        speedo = v

    prev_x = x
    prev_y = y
    prev_z = z
    prev_t = t
    prev_v = v
